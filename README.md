# GeoNexus Travel

GeoNexus Travel is a Trust-Augmented travel concierge platform engineered with an advanced agentic state machine pipeline. It acts as a smart workspace where users can manage, curate, and query a localized "Knowledge Vault" of travel documents, utilizing state-of-the-art Generative AI models.

## Core Features

- **AI Concierge**: A conversational travel agent powered by a multi-tier Gemini failover loop (Gemini 2.5 Flash Lite → 2.0 Flash → 1.5 Flash).
- **Knowledge Vault**: A local, SQLite-backed repository of travel grounding parameters. Users can save AI advice directly to the vault.
- **Human-in-the-Loop Security**: All new knowledge injected into the workspace is scanned for prompt-injection threats. Flagged documents are quarantined in a triage queue pending manual user authorization.
- **Vibe Roulette**: A serendipity engine that randomly surfaces verified grounding nodes to inspire travel planning.

## Architecture

The system is built on a lightweight, highly responsive stack:
- **Backend**: Python 3 / Flask
- **Database**: SQLite / SQLAlchemy
- **Frontend**: Vanilla JavaScript / HTML5 / Modern CSS (Glassmorphism UI)
- **AI Engine**: Google GenAI SDK

## Setup & Installation

1. Create a Python virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Set your Google Gemini API key:
   Create a `.env` file in the root directory and add:
   ```env
   GEMINI_API_KEY=your_api_key_here
   ```
4. Initialize the database and launch the server:
   ```bash
   python app.py
   ```
5. Navigate to `http://localhost:5001/` in your web browser.

## AI Failover Pipeline

GeoNexus is engineered for 100% uptime through a multi-tier AI model failover system. If the primary experimental model hits a rate limit or goes offline, the backend seamlessly routes the user's prompt to a secondary or tertiary legacy model without interrupting the user experience.

## Security & Privacy

This application is designed as a secure, local-first workspace. 
- All SQLite databases (`geonexus.db`) and environment variables (`.env`) are strictly ignored by `.gitignore`. 
- No user data is transmitted to external servers other than the stateless Google GenAI endpoint. 
- Grounding data is manually isolated and verified before it is permitted to enter the RAG pipeline, ensuring the AI model is never compromised by malicious or hallucinated context.
