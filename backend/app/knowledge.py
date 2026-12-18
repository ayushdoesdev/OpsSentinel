import asyncio
from io import BytesIO
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Form, HTTPException, UploadFile
from langchain_openai import AzureOpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pinecone import Pinecone
from pypdf import PdfReader

from .auth import DB, Account
from .config import settings
from .db import Document, records, uid

router = APIRouter()
MAX_SIZE = 4_000_000


async def read_upload(file):
    data = await file.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "Upload limit is 4 MB")
    return data


def extract(data, extension):
    if extension == ".pdf":
        reader = PdfReader(BytesIO(data))
        if len(reader.pages) > 100:
            raise ValueError()
        text = "\n".join(page.extract_text() for page in reader.pages)
    elif extension in (".txt", ".md"):
        text = data.decode("utf-8-sig")
    else:
        raise ValueError()
    if not text.strip() or len(text) > 400000 or "\x00" in text:
        raise ValueError()
    return RecursiveCharacterTextSplitter(
        chunk_size=1000, chunk_overlap=120
    ).split_text(text)


def embeddings():
    return AzureOpenAIEmbeddings(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        azure_deployment=settings.azure_embedding_deployment,
        openai_api_version=settings.openai_api_version,
        max_retries=1,
        timeout=30,
        check_embedding_ctx_length=False,
    )


def index():
    return Pinecone(api_key=settings.pinecone_api_key).Index(
        host=settings.pinecone_host
    )


async def ingest(doc):
    store = index()
    encoder = embeddings()
    for start in range(0, len(doc.chunks), 32):
        batch = doc.chunks[start : start + 32]
        vectors = await encoder.aembed_documents(batch)
        await asyncio.to_thread(
            store.upsert,
            namespace=doc.owner,
            vectors=[
                (
                    f"{doc.id}-{i}",
                    vector,
                    {"document": doc.id, "kind": doc.kind, "part": i},
                )
                for i, vector in enumerate(vectors, start)
            ],
        )


async def retrieve(docs, owner, query, wide):
    sources = {d.id: d for d in docs if d.owner == owner}
    if not sources:
        return []
    if settings.demo_mode:
        terms = {word for word in query.lower().split() if len(word) > 4}
        ranked = sorted(
            (
                (len(terms.intersection(chunk.lower().split())), doc.id, i)
                for doc in sources.values()
                for i, chunk in enumerate(doc.chunks)
            ),
            reverse=True,
        )
        # Avoid returning passages that only share a single generic word with a strong match.
        threshold = 1 if wide or not ranked else max(1, (ranked[0][0] + 1) // 2)
        hits = [(key, i) for score, key, i in ranked if score >= threshold]
    else:
        vector = await embeddings().aembed_query(query)
        result = await asyncio.to_thread(
            index().query,
            namespace=owner,
            vector=vector,
            top_k=8 if wide else 3,
            include_metadata=True,
            filter={
                "kind": {"$in": sorted({doc.kind for doc in sources.values()})},
                "document": {"$in": sorted(sources)},
            },
        )
        hits = []
        for match in result.matches:
            metadata = match.metadata or {}
            key = metadata.get("document")
            part = metadata.get("part")
            if (
                not isinstance(key, str)
                or key not in sources
                or not isinstance(part, (int, float))
                or isinstance(part, bool)
                or not 0 <= part < len(sources[key].chunks)
                or part != int(part)
            ):
                continue
            hit = (key, int(part))
            if hit not in hits:
                hits.append(hit)
    return [
        {
            "source": f"{sources[key].name} · §{i + 1}",
            "text": sources[key].chunks[i],
            "kind": "Knowledge",
        }
        for key, i in hits[: 8 if wide else 3]
    ]


@router.get("/documents")
async def documents(user: Account, db: DB):
    return [
        dict(id=d.id, name=d.name, kind=d.kind, parts=len(d.chunks), created=d.created)
        for d in await records(db, Document, user.id)
    ]


@router.post("/documents", status_code=201)
async def upload(
    user: Account,
    db: DB,
    file: UploadFile,
    kind: Literal["Runbook", "Documentation", "Postmortem"] = Form(),
):
    name = Path(file.filename or "").name[:200]
    data = await read_upload(file)
    try:
        chunks = await asyncio.to_thread(extract, data, Path(name).suffix.lower())
    except Exception:
        raise HTTPException(
            422,
            "Provide a readable PDF (up to 100 pages), UTF-8 Markdown or TXT, up to 400k characters",
        )
    doc = Document(id=uid(), owner=user.id, name=name, kind=kind, chunks=chunks)
    return await save_document(db, doc)


async def save_document(db, doc):
    if not settings.demo_mode:
        try:
            await ingest(doc)
        except Exception:
            raise HTTPException(
                502, "Indexing failed. Check Azure and Pinecone settings."
            )
    db.add(doc)
    await db.commit()
    return {"id": doc.id}
