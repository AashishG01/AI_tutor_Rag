# RAG-Based AI Tutor with Image Retrieval

This project is a fully functional AI-powered chatbot designed to act as a personal tutor. It uses a Retrieval-Augmented Generation (RAG) pipeline to answer questions based only on the content of a user-uploaded PDF (like a textbook chapter).

A key feature is its ability to automatically retrieve and display relevant diagrams from a predefined set, enhancing the AI's explanations with visual aids.

---

## Features

* **Dynamic PDF Upload:** Users can upload any chapter PDF to create a new, query-able topic on the fly.
* **Grounded RAG Pipeline:** Ensures answers come strictly from the uploaded PDF content, preventing hallucinations.
* **Smart Image Retrieval:** Automatically selects the most relevant diagram based on query similarity.
* **Interactive Chat UI:** Clean, full-screen interface made with HTML, CSS, and JavaScript.
* **FastAPI Backend:** High-performance asynchronous backend powering the system.
* **Configurable LLM:** Easily switch between Groq, OpenAI, etc.

---

# RAG Pipeline Explanation

## What is RAG?
RAG stands for **Retrieval-Augmented Generation**.

Standard LLMs (like ChatGPT) are like students who have memorized the internet up to a certain date. If you ask them about a specific, private document (like your textbook chapter), they don't know it.

RAG changes the workflow. Instead of relying on memory, RAG gives the AI an "Open Book" test. It allows the AI to look up specific information from your document before answering.

---

## Phase 1: The Ingestion Pipeline (The "Upload" Step)
This phase happens when you click "Upload & Process". The goal is to convert your PDF into a format that the computer can "understand" and search quickly.

### Step 1: Extraction (Reading the Book)
- **Code**: `pypdf.PdfReader`
- **Action**: The code opens the PDF file and scrapes all the text from every page into one giant string of text.
- **Analogy**: Imagine taking a textbook and typing out every single word into a long Notepad file.

### Step 2: Chunking (Breaking it Down)
- **Code**: `RecursiveCharacterTextSplitter`
- **Action**: LLMs have a limit on how much text they can read at once. We cannot feed the whole book. So, we split the text into smaller pieces called "Chunks".
- **Chunk Size**: 1000 characters (roughly 1-2 paragraphs)
- **Overlap**: 200 characters (to ensure sentences aren't cut in half awkwardly)
- **Analogy**: Cutting that long Notepad file into index cards. Each card has one or two paragraphs of information.

### Step 3: Vector Embeddings (The Magic Translation)
- **Code**: `SentenceTransformer('all-MiniLM-L6-v2')`
- **Action**: This is the most critical step. We pass every text chunk through an "Embedding Model." The model converts the text into a Vector (a list of 384 floating-point numbers). These numbers represent the meaning (semantics) of the text, not just the keywords.
- **Analogy**: If you have a card about "Canines," the Librarian (Model) labels it with numbers that mean "Dog-related." If you have a card about "Puppies," it gets similar numbers.

### Step 4: Indexing (Filing it Away)
- **Code**: FAISS (Facebook AI Similarity Search)
- **Action**: We store these vectors in a specialized database (Vector Store).
- **Analogy**: We put all our index cards into a hyper-organized filing cabinet where cards with similar meanings are stored physically close to each other.

---

## Phase 2: The Inference Pipeline (The "Chat" Step)
This phase happens when you type a question and hit "Send".

### Step 1: Query Embedding (Translating the Question)
- **Input**: User asks: "How does a bell produce sound?"
- **Action**: We use the same Embedding Model from Phase 1 to convert this question into a Vector (numbers).
- **Reason**: We need the question to be in the same "language" (numbers) as our stored chunks.

### Step 2: Similarity Search (Retrieval)
- **Code**: `vector_store.similarity_search(query, k=4)`
- **Action**: The system looks at the vector of your question and scans the FAISS index. It finds the top 4 chunks (K=4) that are mathematically closest to your question vector.
- **The Math**: It calculates the distance (Cosine Similarity) between the question vector and the chunk vectors.
- **Analogy**: The Librarian looks at your question ("Bell sound") and runs to the filing cabinet. They pull out the 4 index cards that are most relevant to bells and vibration.

### Step 3: Image Retrieval (The Side Quest)
- **Action**: Parallel to Step 2, the system also searches the Image Index.
- **Process**: It compares your question ("Bell sound") against the descriptions we stored in images.json (e.g., "Diagram of a school bell vibrating").
- **Result**: It picks the single best match (K=1).

### Step 4: Prompt Augmentation (The "Open Book")
- **Action**: We construct a massive prompt for the LLM. It looks like this:

```
SYSTEM: You are a helpful AI Tutor.

CONTEXT (The 4 chunks we found):
1. "A bell creates sound by vibrating..."
2. "Vibrations push air particles..."
...

USER QUESTION: "How does a bell produce sound?"

INSTRUCTION: Answer the question using ONLY the context above.
```

### Step 5: Generation (The Answer)
- **Code**: `client.chat.completions.create` (Groq/OpenAI)
- **Action**: We send that augmented prompt to the LLM.
- **Result**: The LLM reads the context we provided and generates a natural language answer. It doesn't need to "know" about bells beforehand; it just summarizes the chunks we gave it.

### Step 6: Response Delivery
- **Action**: The backend sends the text answer + the image URL back to the frontend.
- **Frontend**: Displays the text and renders the image tag `<img src="...">`.

---

## Summary Architecture Diagram
Here is the complete flow in a simple view:

**Upload**: PDF ➔ Text ➔ Chunks ➔ Vectors ➔ FAISS DB.

**Chat**: Question ➔ Vector ➔ Search FAISS ➔ Get Relevant Chunks.

**Answer**: Context + Question ➔ LLM ➔ Final Answer.

---

### Image Retrieval Logic

The image retrieval system is designed to find the most relevant diagram for a user's question using **Semantic Similarity Search**. It operates parallel to the text retrieval pipeline.

**The Logic Flow:**

1.  **Metadata Association:**
    Each image in the `static/images/` directory is paired with a rich text description in `images.json`. This includes a `title`, specific `keywords`, and a detailed `description`.

      * *Example:* The file `bell.png` is associated with the text: *"Bell Vibration. bell, vibration, sound. A diagram showing how a ringing bell vibrates..."*

2.  **Vector Indexing (Ingestion Phase):**
    When the server starts (or during upload), the application reads the `images.json` file. It concatenates the title, keywords, and description into a single string for each image.
    It then uses the **SentenceTransformer** model (`all-MiniLM-L6-v2`) to convert this string into a high-dimensional vector (embedding). These vectors are stored in a separate **FAISS Index** specifically for images.

3.  **Query Embedding (Chat Phase):**
    When a user asks a question (e.g., *"How does sound travel?"*), that specific question is converted into a vector using the same embedding model.

4.  **Similarity Search:**
    The system performs a specific search on the Image FAISS Index:

      * It calculates the **Cosine Similarity** (distance) between the *User's Question Vector* and all the *Image Description Vectors*.
      * It retrieves the **top 1 (K=1)** result that has the closest mathematical meaning to the question.

5.  **Filtering & Display:**
    The system checks the similarity score. If the score is within an acceptable threshold (meaning the image is relevant), the system returns the image URL to the frontend to be displayed alongside the text answer.

-----

### Prompts Used

The application uses a specific **Retrieval-Augmented Generation (RAG)** prompt template designed to force the LLM to act as a tutor and strictly ground its answers in the provided context.

#### The "System" & "User" Prompt Structure

We utilize a structured prompt that combines instructions, retrieved context, and the user's query.

**The Template:**

```python
RAG_PROMPT_TEMPLATE = """
You are an AI Tutor. Your goal is to help the user understand a topic based on the provided text from their chapter.

INSTRUCTIONS:
1.  Answer the user's question **only** using the context provided below.
2.  If the context doesn't contain the answer, state clearly "I'm sorry, but I cannot answer that question based on the provided text."
3.  Be helpful, clear, and concise.
4.  Do not make up information.

CONTEXT FROM THE CHAPTER:
{context}

USER'S QUESTION:
{question}

YOUR ANSWER:
"""
```

**Explanation of the Prompt Engineering:**

  * **Role Definition:** *"You are an AI Tutor"* sets the tone to be educational and helpful.
  * **Constraint (The "Grounding" Rule):** *"Answer... **only** using the context provided"* is the most critical line. It prevents "Hallucination" (making things up) and ensures the AI doesn't use outside knowledge that might conflict with the textbook chapter.
  * **Negative Constraint:** *"If the context doesn't contain the answer..."* ensures the AI admits ignorance rather than guessing, which builds trust with the user.
  * **Dynamic Injection:**
      * `{context}`: This placeholder is replaced by the top 4 relevant text chunks retrieved from the PDF.
      * `{question}`: This placeholder is replaced by the actual question the user typed.


## Technology Stack

### Backend (Python)

* FastAPI & uvicorn
* pypdf
* langchain & langchain-text-splitters
* sentence-transformers (local embeddings)
* faiss-cpu (vector search)
* Groq (LLaMA 3.3 70B)
* python-dotenv

### Frontend (JavaScript)

* HTML5
* CSS3
* JavaScript (ES6+)
* fetch API

---

## Setup and Installation

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd rag-tutor-project
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
```

Activate the virtual environment:

**Windows:**

```bash
venv\Scripts\activate
```

**Mac/Linux:**

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## 3. Configure API Keys

Create a `.env` file inside the backend folder:

```
GROQ_API_KEY=gsk_YourSecretGroqApiKeyGoesHere
```

The backend uses Groq by default. You may switch to OpenAI by editing the client initialization in `main.py`.

---

## 4. Add Your Images

Place your images inside:

```
backend/static/images/
```

Example `images.json` entry:

```json
[
  {
    "id": "img_001",
    "filename": "bell.png",
    "title": "Bell Vibration",
    "keywords": ["bell", "vibration", "sound", "source", "ringing"],
    "description": "A diagram showing how a ringing bell vibrates to create sound waves."
  },
  {
    "id": "img_002",
    "filename": "VocalCordsDiagram.jpg",
    "title": "Vocal Cords Diagram",
    "keywords": ["vocal cords", "voice", "sound", "human", "lungs", "air"],
    "description": "A diagram showing how air from the lungs passes through vocal cords to produce sound."
  }
]
```

---

## 5. Run the Application

### Backend

```bash
uvicorn main:app --reload
```

Runs at: `http://127.0.0.1:8000`

### Frontend

```bash
cd frontend
python -m http.server 5500
```

Runs at: `http://127.0.0.1:5500/frontend/index.html`

---

## API Endpoints

### **POST /upload**

Handles PDF upload.

**Process:** Extract text → chunk text → create embeddings → process image metadata → create image embeddings → store both into FAISS.

**Returns:**

```json
{ "topicId": "...", "message": "..." }
```

---

### **POST /chat**

Handles user query.

**Process:** Embed query → retrieve similar PDF chunks → retrieve best matching image → build prompt → generate answer.

**Returns:**

```json
{ "answer": "...", "image_url": "..." }
```




