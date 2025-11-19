import os
import json
import shutil
import uuid
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
from openai import OpenAI
from groq import Groq

# PDF and RAG specific imports
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import SentenceTransformerEmbeddings
from langchain_community.vectorstores import FAISS

# --- 1. Configuration and Setup ---
load_dotenv()

app = FastAPI()

# Allow frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"], # For development. In production, list your frontend's URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files (for images)
os.makedirs("static/images", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Storage setup
STORAGE_DIR = "storage"
os.makedirs(STORAGE_DIR, exist_ok=True)

# In-memory "database" to track topics
# Key: topicId, Value: { "text_index_path": "...", "image_index_path": "..." }
topics_db = {}

# --- 2. Initialize Models ---

# Initialize the embedding model (runs locally)
print("Loading embedding model...")
embedding_model = SentenceTransformerEmbeddings(model_name="all-MiniLM-L6-v2")
print("Embedding model loaded.")

# Initialize a text splitter
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200
)

# Initialize OpenAI client
# client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# RAG Prompt Template
RAG_PROMPT_TEMPLATE = """
You are an AI Tutor. Your goal is to help the user understand a topic based on the provided text from their chapter.

INSTRUCTIONS:
1.  Answer the user's question **only** using the context provided below.
2.  If the context doesn't contain the answer, state clearly "I'm sorry, but I cannot answer that question based on the provided text."
3.  Be helpful, clear, and concise.
4.  Do not make up information.
5. **CRITICAL FOR DIAGRAMS:** If the user asks for a diagram or image, DO NOT say "I cannot show images" or "The text does not contain a diagram". 
   Instead, **describe the concept** in detail based on the text and conclude with: "If a relevant diagram is available in my database, it will be displayed below this message."


CONTEXT FROM THE CHAPTER:
{context}

USER'S QUESTION:
{question}

YOUR ANSWER:
"""

# --- 3. Pydantic Models (Data Validation) ---

class ChatRequest(BaseModel):
    topicId: str
    query: str

class UploadResponse(BaseModel):
    topicId: str
    message: str

class ChatResponse(BaseModel):
    answer: str
    image_url: str | None

# --- 4. API Endpoints ---

@app.get("/")
def read_root():
    return {"message": "AI Tutor RAG API is running!"}

@app.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    try:
        # 1. Generate a unique ID for this "topic"
        topic_id = str(uuid.uuid4())
        topic_path = os.path.join(STORAGE_DIR, topic_id)
        os.makedirs(topic_path, exist_ok=True)

        # 2. Save the PDF
        pdf_path = os.path.join(topic_path, file.filename)
        with open(pdf_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # 3. Extract Text from PDF
        print(f"[{topic_id}] Extracting text...")
        reader = PdfReader(pdf_path)
        raw_text = ""
        for page in reader.pages:
            raw_text += page.extract_text()
        
        if not raw_text:
            raise HTTPException(status_code=400, detail="Could not extract text from PDF.")

        # 4. Chunk the Text
        print(f"[{topic_id}] Chunking text...")
        text_chunks = text_splitter.split_text(raw_text)

        # 5. Create Text Vector Store (FAISS)
        print(f"[{topic_id}] Creating text embeddings...")
        text_vector_store = FAISS.from_texts(texts=text_chunks, embedding=embedding_model)
        
        text_index_path = os.path.join(topic_path, "text_index.faiss")
        text_vector_store.save_local(text_index_path)
        print(f"[{topic_id}] Text index saved.")

        # --- 6. Process and Index Image Metadata ---
        image_metadata_path = "static/images.json"
        
        with open(image_metadata_path, 'r') as f:
            image_metadata = json.load(f)

        image_docs = []
        image_meta_list = []
        for item in image_metadata:
            content = f"Title: {item['title']}. Keywords: {', '.join(item['keywords'])}. Description: {item['description']}"
            image_docs.append(content)
            image_meta_list.append(item)

        print(f"[{topic_id}] Creating image embeddings...")
        image_vector_store = FAISS.from_texts(texts=image_docs, embedding=embedding_model, metadatas=image_meta_list)
        
        image_index_path = os.path.join(topic_path, "image_index.faiss")
        image_vector_store.save_local(image_index_path)
        print(f"[{topic_id}] Image index saved.")

        # 7. Save topic info to our "database"
        topics_db[topic_id] = {
            "text_index_path": text_index_path,
            "image_index_path": image_index_path,
        }

        return {"topicId": topic_id, "message": "File processed and topic created successfully."}

    except Exception as e:
        print(f"Error during upload: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {e}")


@app.post("/chat", response_model=ChatResponse)
async def chat_with_topic(request: ChatRequest):
    try:
        # 1. Check if topic exists
        if request.topicId not in topics_db:
            raise HTTPException(status_code=404, detail="Topic not found. Please upload the PDF first.")
        
        topic_info = topics_db[request.topicId]

        # 2. Load the Vector Stores for this topic
        print(f"[{request.topicId}] Loading indexes...")
        text_vector_store = FAISS.load_local(
            topic_info["text_index_path"], 
            embedding_model, 
            allow_dangerous_deserialization=True
        )
        image_vector_store = FAISS.load_local(
            topic_info["image_index_path"], 
            embedding_model, 
            allow_dangerous_deserialization=True
        )

        # --- 3. RAG: Retrieve Relevant Text Chunks ---
        print(f"[{request.topicId}] Retrieving text chunks...")
        retrieved_docs = text_vector_store.similarity_search(request.query, k=4)
        context_text = "\n\n---\n\n".join([doc.page_content for doc in retrieved_docs])

        # --- 4. RAG: Generate Answer from LLM ---
        print(f"[{request.topicId}] Generating LLM answer...")
        formatted_prompt = RAG_PROMPT_TEMPLATE.format(
            context=context_text,
            question=request.query
        )
        
        # response = client.chat.completions.create(
        #     model="gpt-3.5-turbo",
        #     messages=[
        #         {"role": "system", "content": "You are a helpful AI tutor."},
        #         {"role": "user", "content": formatted_prompt}
        #     ],
        #     temperature=0.3
        # )
        response = client.chat.completions.create(
            
            model="llama-3.3-70b-versatile", 
            messages=[
                {"role": "system", "content": "You are a helpful AI tutor."},
                {"role": "user", "content": formatted_prompt}
            ],
            temperature=0.3
        )
                
        llm_answer = response.choices[0].message.content

        # --- 5. Image Retrieval ---
        print(f"[{request.topicId}] Retrieving relevant image...")
        retrieved_images = image_vector_store.similarity_search_with_score(request.query, k=1)
        
        image_url = None
        if retrieved_images:
            best_image_doc, score = retrieved_images[0]
            
            # FAISS L2 distance score (lower is better). Tune this threshold.
            if score < 1.5: 
                image_filename = best_image_doc.metadata['filename']
                # Construct the full, public-facing URL
                image_url = f"http://localhost:8000/static/images/{image_filename}"
                print(f"[{request.topicId}] Found image: {image_filename} with score {score}")

        # 6. Return the final response
        return {"answer": llm_answer, "image_url": image_url}

    except Exception as e:
        print(f"Error during chat: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred during chat: {e}")

# Command to run the app: uvicorn main:app --reload