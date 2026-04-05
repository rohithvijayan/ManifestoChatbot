# PRD: LDF Kerala Manifesto Chatbot
**Version:** 1.0  
**Stack:** Next.js 14 · TypeScript · Supabase (pgvector) · Claude Haiku · Tailwind CSS  
**Target:** Web app (WhatsApp-style UI), mobile-first

---

## 1. Overview

A Malayalam-first, WhatsApp-style chatbot that lets Kerala citizens query the LDF election manifesto in Malayalam or English. The system parses two Malayalam PDF manifestos, chunks and embeds the content into Supabase pgvector, and answers questions using RAG (Retrieval-Augmented Generation) with Claude Haiku — keeping costs near-zero at scale.

---

## 2. Goals

| Goal | Description |
|------|-------------|
| Malayalam-first | All UI labels in Malayalam with English subtitles |
| Bilingual queries | User can ask in Malayalam or English; bot replies in the same language |
| Cheap to run | Target < ₹0.10 per conversation using Claude Haiku + pgvector |
| WhatsApp feel | Pixel-faithful dark WhatsApp UI — familiar to Kerala users |
| Accurate answers | RAG over actual manifesto text — no hallucination of policies |
| Quick-tap topics | 8 category buttons so users can explore without typing |

---

## 3. Tech Stack

```
Frontend:   Next.js 14 (App Router) + TypeScript + Tailwind CSS
AI:         Anthropic Claude claude-haiku-4-5 (claude-haiku-4-5-20251001)
Embeddings: OpenAI text-embedding-3-small
Vector DB:  Supabase (pgvector extension)
PDF Parser: Python script (pdfplumber) — one-time ingestion
Hosting:    Vercel (frontend) + Supabase (DB)
```

---

## 4. Repository Structure

```
ldf-chatbot/
├── app/
│   ├── page.tsx                   # Main chatbot page
│   ├── layout.tsx
│   └── api/
│       ├── chat/
│       │   └── route.ts           # POST /api/chat — main RAG chat endpoint
│       └── ingest/
│           └── route.ts           # POST /api/ingest — PDF ingestion trigger (admin only)
├── components/
│   ├── ChatWindow.tsx             # Scrollable message list
│   ├── MessageBubble.tsx          # Individual message (user / bot)
│   ├── CategoryGrid.tsx           # 8 quick-tap category buttons
│   ├── TypingIndicator.tsx        # Animated 3-dot indicator
│   ├── ChatHeader.tsx             # WhatsApp-style top bar
│   └── ChatInput.tsx              # Text input + send button
├── lib/
│   ├── supabase.ts                # Supabase client (server + browser)
│   ├── embeddings.ts              # OpenAI embedding helper
│   ├── retrieval.ts               # pgvector similarity search
│   └── prompts.ts                 # System prompt templates
├── scripts/
│   └── ingest.py                  # One-time PDF → chunks → Supabase script
├── types/
│   └── chat.ts                    # TypeScript types
├── .env.local.example
├── supabase/
│   └── migrations/
│       └── 001_create_manifesto_chunks.sql
└── README.md
```

---

## 5. Database Schema

### Run this migration in Supabase:

```sql
-- supabase/migrations/001_create_manifesto_chunks.sql

-- Enable pgvector
create extension if not exists vector;

-- Manifesto chunks table
create table manifesto_chunks (
  id          bigserial primary key,
  content     text not null,
  embedding   vector(1536),           -- text-embedding-3-small dimensions
  category    text,                   -- welfare | infrastructure | education | etc.
  source_file text,                   -- which PDF this came from
  page_num    integer,
  chunk_index integer,
  created_at  timestamptz default now()
);

-- Index for fast similarity search
create index on manifesto_chunks
  using ivfflat (embedding vector_cosine_ops)
  with (lists = 100);

-- RLS: public read, no write
alter table manifesto_chunks enable row level security;
create policy "Public read" on manifesto_chunks
  for select using (true);
```

---

## 6. PDF Ingestion Script

### `scripts/ingest.py`

This is a **one-time** script. Run it locally after placing both PDFs in `scripts/pdfs/`.

```
Requirements:
  pip install pdfplumber openai supabase python-dotenv

Usage:
  python scripts/ingest.py

Environment variables needed (in scripts/.env):
  OPENAI_API_KEY=...
  SUPABASE_URL=...
  SUPABASE_SERVICE_KEY=...
```

**Script logic:**
1. Read both PDFs using `pdfplumber`
2. Extract text page by page
3. Chunk each page into ~400 token segments with 50 token overlap
4. For each chunk, call OpenAI `text-embedding-3-small` to get a 1536-dim embedding
5. Insert `{ content, embedding, source_file, page_num, chunk_index }` into Supabase
6. Auto-detect category by scanning for keywords (see category map below)
7. Print progress — expect ~200–400 chunks total for 2 manifestos

**Category keyword map (Malayalam terms):**

```python
CATEGORY_KEYWORDS = {
  "welfare":        ["ക്ഷേമം", "പെൻഷൻ", "ആരോഗ്യം", "ആശുപത്രി", "കരുണ"],
  "infrastructure": ["റോഡ്", "പാലം", "നിർമ്മാണം", "ഗതാഗതം", "തുറമുഖം"],
  "education":      ["വിദ്യാഭ്യാസം", "സ്കൂൾ", "കോളേജ്", "സർവ്വകലാശാല"],
  "employment":     ["തൊഴിൽ", "ജോലി", "സ്വയംതൊഴിൽ", "വേതനം"],
  "agriculture":    ["കൃഷി", "കർഷകൻ", "ഭൂമി", "ജലസേചനം"],
  "women":          ["സ്ത്രീ", "കുടുംബശ്രീ", "മഹിളാ", "ലിംഗ സമത്വം"],
  "it":             ["ഐടി", "ഡിജിറ്റൽ", "സോഫ്റ്റ്‌വെയർ", "സ്മാർട്ട്"],
  "environment":    ["പരിസ്ഥിതി", "മരം", "ജലം", "മലിനീകരണം"],
}
```

---

## 7. API Routes

### `POST /api/chat`

**Request body:**
```typescript
{
  message: string;         // User's question (Malayalam or English)
  history: {               // Previous messages for context
    role: "user" | "assistant";
    content: string;
  }[];
  category?: string;       // If user tapped a category button
}
```

**Response:**
```typescript
{
  reply: string;           // Bot's answer
  sources?: string[];      // Optional: source page references
}
```

**Route logic:**
1. Detect language of `message` (simple heuristic: if >30% Malayalam Unicode range `\u0D00-\u0D7F`, treat as Malayalam)
2. Embed `message` using OpenAI `text-embedding-3-small`
3. Query Supabase pgvector for top 5 nearest chunks (cosine similarity), filtered by `category` if provided
4. Build context string from retrieved chunks
5. Call Claude Haiku with system prompt + context + conversation history
6. Return streamed or full reply

**System prompt template (in `lib/prompts.ts`):**

```
You are a helpful assistant for the LDF (Left Democratic Front) Kerala election manifesto.

LANGUAGE RULE: Detect the language of the user's question. If Malayalam → reply in Malayalam. If English → reply in English. Never mix languages in a single reply.

CONTEXT: Use ONLY the following manifesto excerpts to answer. Do not invent policies.
--- MANIFESTO EXCERPTS ---
{retrieved_chunks}
---

FORMATTING:
- Keep replies concise (3–6 points max)
- Use numbered lists for policy points
- End with: "കൂടുതൽ ചോദ്യങ്ങൾ ഉണ്ടെങ്കിൽ ചോദിക്കൂ 😊" (if Malayalam) or "Feel free to ask more! 😊" (if English)
- If the answer isn't in the manifesto, say so honestly — don't guess

CATEGORY CONTEXT (if tapped): {category_label}
```

---

## 8. Frontend Components

### `app/page.tsx` — Root page

```typescript
// State:
// - messages: Message[]
// - isLoading: boolean
// - showCategories: boolean (true initially, false after first interaction)

// On mount: show welcome message + CategoryGrid
// On send: POST to /api/chat, append user bubble, show TypingIndicator, append bot reply
// Auto-scroll to bottom on each new message
```

### `types/chat.ts`

```typescript
export interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: Date;
  showCategories?: boolean;   // only on welcome message
}

export interface Category {
  id: string;
  label: string;       // Malayalam
  sublabel: string;    // English
  emoji: string;
}
```

### `components/CategoryGrid.tsx`

8 buttons in a 2-column grid. Each button shows emoji + Malayalam label + English sublabel.

**Categories:**
```typescript
const CATEGORIES: Category[] = [
  { id: "welfare",        label: "ക്ഷേമ പദ്ധതികൾ",      sublabel: "Welfare Schemes",     emoji: "🏥" },
  { id: "infrastructure", label: "അടിസ്ഥാന സൗകര്യം",    sublabel: "Infrastructure",       emoji: "🏗️" },
  { id: "education",      label: "വിദ്യാഭ്യാസം",         sublabel: "Education",            emoji: "📚" },
  { id: "employment",     label: "തൊഴിൽ",               sublabel: "Employment",           emoji: "💼" },
  { id: "agriculture",    label: "കൃഷി",                sublabel: "Agriculture & Farmers",emoji: "🌾" },
  { id: "women",          label: "സ്ത്രീ ശാക്തീകരണം",   sublabel: "Women Empowerment",    emoji: "👩" },
  { id: "it",             label: "ഐടി & ഡിജിറ്റൽ",     sublabel: "IT & Digital Kerala",  emoji: "💻" },
  { id: "environment",    label: "പരിസ്ഥിതി",           sublabel: "Environment",          emoji: "🌿" },
];
```

When tapped, sends message: `"[CATEGORY_TAP] ${category.id}"` to `/api/chat` with `category` field set.

### `components/MessageBubble.tsx`

- User messages: right-aligned, `#005c4b` background, white text, rounded `12px 2px 12px 12px`
- Bot messages: left-aligned, `#1f2c34` background, white text, rounded `2px 12px 12px 12px`
- Timestamp bottom-right in `#8696a0`, 10px
- Double checkmark `✓✓` on user messages

### `components/ChatHeader.tsx`

```
[LDF Star Logo] LDF Kerala
                മാനിഫെസ്റ്റോ ചാറ്റ്ബോട്ട് • Manifesto Bot
```
Background `#1f2c34`, border-bottom `#2a3942`.

### `components/TypingIndicator.tsx`

Three dots, `#8696a0`, bounce animation with staggered `animation-delay` (0s, 0.2s, 0.4s). Show while `isLoading` is true.

### `components/ChatInput.tsx`

- Full-width text input, placeholder: `"ഒരു ചോദ്യം ടൈപ്പ് ചെയ്യൂ... / Ask in English..."`
- Background `#2a3942`, rounded pill
- Send button: circular, `#00a884` when active, `#2a3942` when empty
- Submit on Enter key (no shift) or button click

---

## 9. Visual Design Spec

### Color palette (CSS variables)

```css
:root {
  --bg-outer:      #0b141a;   /* page background */
  --bg-chat:       #111b21;   /* chat window */
  --bg-header:     #1f2c34;   /* header + bot bubbles */
  --bg-input:      #2a3942;   /* input field */
  --bg-user:       #005c4b;   /* user bubble */
  --bg-active:     #00a884;   /* send button active */
  --text-primary:  #e9edef;
  --text-muted:    #8696a0;
  --border:        #2a3942;
}
```

### Layout

- Max width: `420px`, centered, full-height (`100dvh`)
- Box shadow on the phone frame: `0 0 80px rgba(0,0,0,0.8)`
- Chat area scrollable, header + input fixed
- Custom scrollbar: 4px, `#2a3942` thumb

### Font

Use `Noto Sans Malayalam` (Google Fonts) for proper Malayalam rendering:
```html
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Malayalam:wght@400;600&display=swap" rel="stylesheet">
```
Fallback: `'Segoe UI', sans-serif`

---

## 10. Environment Variables

```bash
# .env.local

# Anthropic
ANTHROPIC_API_KEY=sk-ant-...

# OpenAI (for embeddings only)
OPENAI_API_KEY=sk-...

# Supabase
NEXT_PUBLIC_SUPABASE_URL=https://xxx.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_KEY=eyJ...   # server-only, for ingestion

# Admin secret (to protect /api/ingest)
INGEST_SECRET=your-secret-here
```

---

## 11. Cost Estimate

| Item | Rate | At 1,000 users × 5 msgs |
|------|------|--------------------------|
| Claude Haiku input | $0.80/M tokens | ~$0.40 |
| Claude Haiku output | $4.00/M tokens | ~$0.80 |
| OpenAI embeddings (query) | $0.02/M tokens | ~$0.01 |
| Supabase (free tier) | $0 | $0 |
| Vercel (free tier) | $0 | $0 |
| **Total** | | **~$1.20** |

Ingestion cost (one-time): ~$0.01 for embedding 400 chunks.

---

## 12. Build Order for Claude Code

Build in this exact sequence:

1. **Supabase setup** — Run SQL migration, confirm pgvector is enabled
2. **`scripts/ingest.py`** — PDF parser + chunker + embedding + insert
3. **`lib/supabase.ts`** — Supabase client (server + browser)
4. **`lib/embeddings.ts`** — OpenAI embedding wrapper
5. **`lib/retrieval.ts`** — pgvector similarity search function
6. **`lib/prompts.ts`** — System prompt builder
7. **`app/api/chat/route.ts`** — Main chat API route
8. **`types/chat.ts`** — TypeScript interfaces
9. **`components/ChatHeader.tsx`**
10. **`components/MessageBubble.tsx`**
11. **`components/TypingIndicator.tsx`**
12. **`components/CategoryGrid.tsx`**
13. **`components/ChatInput.tsx`**
14. **`components/ChatWindow.tsx`**
15. **`app/page.tsx`** — Wire everything together
16. **`app/layout.tsx`** — Add Noto Sans Malayalam font, global CSS
17. **Test** — Run `python scripts/ingest.py`, then `npm run dev`, verify bilingual responses

---

## 13. Key Constraints & Rules

- **Never hallucinate policies** — if retrieved chunks don't contain the answer, say so
- **Never call the chat API client-side** — all Anthropic/OpenAI calls go through `/api/chat`
- **ANTHROPIC_API_KEY must only be used server-side** — never expose in frontend
- **Malayalam Unicode range** for language detection: `\u0D00–\u0D7F`
- **Streaming optional** — implement full response first; streaming can be added later
- **No auth required** — fully public, no login
- **Mobile-first** — test at 390px width (iPhone 14 viewport)

---

## 14. README Instructions

The README should include:

```markdown
## Setup

1. Clone repo
2. `npm install`
3. Copy `.env.local.example` to `.env.local` and fill in keys
4. Run Supabase migration: `supabase db push`
5. Place manifesto PDFs in `scripts/pdfs/`
6. Run ingestion: `cd scripts && pip install -r requirements.txt && python ingest.py`
7. `npm run dev`

## Ingestion

The ingest script only needs to run once (or when PDFs are updated).
It will print progress and total chunks inserted.
```
