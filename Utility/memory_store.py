from charset_normalizer.md import mess_ratio
from openai import AsyncOpenAI
import os
import uuid
from pathlib import Path
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

SUMMARY_PROMPT = (
    "Extract only important, reusable facts or user preferences from this session "
    "as short bullet points (one fact per line). Skip temporary code or chatter."
)


# Project_idr : is a working project directoy path 

class VectorMemoryStore:
    def __init__(self):
        root_dir = Path(os.getenv("MYAGENT_HISTORY_DIR"))
        db_dir = root_dir / "vector_db"
        db_dir.mkdir(parents=True,exist_ok=True)
        
        embed_fn = SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
        client = chromadb.PersistentClient(path=str(db_dir))

        self.collection = client.get_or_create_collection(
            name="global_memory",
            embedding_function=embed_fn,
        )
    def add(self, text: str):
        if text.strip():
            self.collection.add(ids=[str(uuid.uuid4())], documents=[text.strip()])

    
    def search(self,query : str,top_k : int = 3)-> list[str]:
        count = self.collection.count()
        if count == 0:
            return []
        
        res = self.collection.query(query_texts=[query],n_results=min(top_k,count))
        return res['documents'][0]

    async def save_session(self,mesages : list[dict],client : AsyncOpenAI,start_idx : int = 1):
        chat_text = "\n".join(
            f"{m['role']} : {m['content']}" 
            for m in mesages[start_idx : ] 
            if m.get("role") in ("user","assistant") and m.get('content')
        )
        if not chat_text.strip():
            return
        
        responce = await client.chat.completions.create(
            model=os.getenv("MODEL_NAME"),
            messages= [
                {"role" : "system","content" : SUMMARY_PROMPT},
                {"role" : "user" , "content" : chat_text[:4000]}
            ]
        )
        summery = responce.choices[0].message.content or ""
        for line in summery.splitlines():
            clean = line.lstrip("-*. ").strip()
            if clean:
                self.add(clean)
        return len(mesages)
            