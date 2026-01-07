# MUSINSA Style AI

<p align="center">
  <img src="https://via.placeholder.com/600x200?text=MUSINSA+Style+AI" alt="MUSINSA Style AI Banner">
</p>

<p align="center">
  <strong>AI-Powered Fashion Coordination System</strong><br>
  Real-time lookbook generation using actual MUSINSA products
</p>

<p align="center">
  <a href="#features">Features</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#installation">Installation</a> •
  <a href="#usage">Usage</a> •
  <a href="#api">API</a>
</p>

---

## 🌟 Overview

MUSINSA Style AI is an intelligent fashion coordination system that combines state-of-the-art AI technologies to provide personalized outfit recommendations based on actual MUSINSA product inventory.

### Key Capabilities

- **Natural Language Understanding**: Interpret complex styling requests in Korean/English
- **Multimodal Image Generation**: Create photorealistic lookbooks using reference product images
- **Intelligent Product Search**: Context-aware filtering by season, budget, and style preferences
- **Zero-Shot Fashion Tagging**: CLIP-based attribute extraction without training

---

## 🏗️ Architecture

```
musinsa_style_ai/
├── core/                   # Core utilities
│   ├── config.py          # Centralized configuration management
│   └── logger.py          # Structured logging system
├── engine/                 # AI/ML processing engines
│   ├── tagger.py          # CLIP-based fashion attribute tagger
│   ├── planner.py         # GPT-4 powered style planning
│   └── visualizer.py      # Multimodal lookbook generator
├── data/                   # Data management
│   └── repository.py      # Product search & retrieval
├── ui/                     # User interface
│   ├── components.py      # Reusable UI components
│   └── interface.py       # Gradio application
└── main.py                # Application entry point
```

### Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Style Planning | GPT-4 Turbo | Natural language understanding & search strategy |
| Image Generation | Gemini 2.5 Flash / GPT-Image-1 | Multimodal lookbook creation |
| Fashion Tagging | CLIP ViT-B/32 | Zero-shot attribute extraction |
| Segmentation | SAM (Segment Anything) | Precise color extraction |
| UI Framework | Gradio | Interactive web interface |
| API Server | FastAPI | RESTful API endpoints |

---

## ✨ Features

### 1. Intelligent Style Planning
- GPT-4 analyzes user requests to determine optimal search strategy
- Automatic season/budget/preference detection
- Conversation memory for context-aware follow-ups

### 2. Advanced Product Search
- Multi-criteria filtering (category, gender, price, season)
- Duplicate recommendation prevention
- Brand/product requirement handling

### 3. Multimodal Lookbook Generation
- **Gemini 2.5 Flash**: Uses actual product images as visual references
- **GPT-Image-1**: High-quality fallback with detailed prompts
- Professional e-commerce photography style

### 4. CLIP Fashion Tagger
- Zero-shot style classification (casual, street, minimal, etc.)
- Attribute extraction (fit, material, length)
- Mood score analysis
- SAM-based precise color extraction

---

## 🚀 Installation

### Prerequisites

- Python 3.10+
- CUDA-compatible GPU (recommended for CLIP/SAM)
- OpenAI API key
- (Optional) Google Gemini API key

### Quick Start

```bash
# Clone the repository
git clone https://github.com/musinsa/style-ai.git
cd style-ai

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install SAM (optional, for better color extraction)
pip install git+https://github.com/facebookresearch/segment-anything.git

# Configure environment
cp musinsa_style_ai/.env.example musinsa_style_ai/.env
# Edit .env with your API keys

# Run the application
python -m musinsa_style_ai.main --mode gradio
```

### Docker

```bash
docker build -t musinsa-style-ai .
docker run -p 8000:8000 -e OPENAI_API_KEY=sk-xxx musinsa-style-ai
```

---

## 📖 Usage

### Gradio UI

```bash
python -m musinsa_style_ai.main --mode gradio --share
```

Open `http://localhost:8000` in your browser.

### FastAPI Server

```bash
python -m musinsa_style_ai.main --mode api --port 8000
```

### CLI Mode

```bash
python -m musinsa_style_ai.main --mode cli
```

### Example Requests

```
# Korean
"여름 데일리 코디 추천해줘, 20만원 안쪽으로"
"스트릿 감성 코디, 후드티랑 와이드 팬츠로"
"면접용 깔끔한 오피스룩"

# English
"Recommend a casual summer outfit under 200,000 won"
"Street style with hoodie and wide pants"
```

---

## 🔌 API Reference

### POST /api/coordinate

Create outfit coordination.

**Request:**
```json
{
  "user_query": "여름 데일리 코디 추천해줘",
  "gender": "남성",
  "chat_history": []
}
```

**Response:**
```json
{
  "success": true,
  "lookbook_url": "data:image/png;base64,...",
  "description": "시원한 여름 데일리 코디입니다...",
  "products": {
    "top": {
      "name": "오버핏 반팔 티셔츠",
      "brand": "무신사 스탠다드",
      "price": 29000,
      "url": "https://musinsa.com/..."
    },
    "pants": {...},
    "shoes": {...}
  }
}
```

### GET /api/health

Health check endpoint.

### GET /api/stats

Product statistics.

---

## 📊 Performance

| Metric | Value |
|--------|-------|
| Average Response Time | < 15s |
| Image Generation Quality | 1024x1536 HD |
| Product Match Accuracy | ~85% |
| Supported Categories | tops, pants, shoes, outer |

---

## 🔧 Configuration

Key environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | OpenAI API key | Required |
| `GEMINI_API_KEY` | Google Gemini key | Optional |
| `DATA_PATH` | Product data directory | `./source` |
| `DEVICE` | ML device (cuda/mps/cpu) | `auto` |

---

## 📝 License

This project is proprietary to MUSINSA.

---

## 👥 Team

Developed by MUSINSA AI Team

---

<p align="center">
  <strong>Built with ❤️ for Korean Fashion</strong>
</p>
