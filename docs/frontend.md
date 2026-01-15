# SAGE Frontend Architecture & Design

## Overview
The SAGE frontend is a high-performance, real-time React application designed for enterprise-grade Strategic AI. It follows a modular, state-driven architecture that prioritizes clarity, speed, and verifiable AI reasoning.

## Technology Stack
- **Framework**: React 19 + TypeScript
- **Styling**: Tailwind CSS 4 + shadcn/ui
- **Icons**: Lucide React
- **Animations**: Framer Motion (planned)
- **Backend**: Convex (Real-time data synchronization)
- **Visuals**: React Force Graph (for Knowledge Graph exploration)

## Core Navigation Flows

### 1. Authentication Flow
- **Entry**: Users land on the Auth page.
- **Modes**: Login (Enterprise SSO ready) or Register.
- **Experience**: Background features dynamic OKLCH gradients with blur effects for a premium feel.

### 2. Knowledge Ingestion & Management
- **Dashboard**: High-level stats, recent documents, and growth trends.
- **Knowledge Base**: A tabular view of all documents with processing status.
- **Document Detail**: 
  - Dual-pane viewer (Source Viewer + Document Graph).
  - Entity sidebar showing extracted concepts and extraction confidence.
  - Deep-linking support (planned) for citations.

### 3. Ask SAGE (Hybrid RAG)
- **Interface**: AI-centric chat with a focus on verification.
- **Citations**: Interactive source markers that show snippets and link back to original documents.
- **Web Context**: Integrated toggle for real-time web search augmentation.

### 4. Search & Discovery
- **Global Search**: Unified search across documents, graph nodes, and chat history.
- **Insights Explorer**: Full-screen Knowledge Graph visualization for exploring cross-document relationships.

## Key Component Structure
```
src/
├── components/
│   ├── Auth/           # Login, Register, Recovery
│   ├── Layout/         # Sidebar, Main Shell, Header
│   ├── Dashboard/      # Welcome view, Stats cards
│   ├── KnowledgeBase/  # Document list, Document Detail (Viewer)
│   ├── AskSage/        # Chat interface, Citation markers
│   ├── Insights/       # Graph visualization
│   ├── Search/         # Global search results
│   └── Settings/       # Profile, Security, AI Config
├── hooks/              # Custom Convex/UI hooks
├── lib/                # Utils (Tailwind merge, etc.)
└── types/              # TypeScript interfaces
```

## Design Principles
- **Verifiability**: AI answers must always link back to source material.
- **Modality**: Native support for PDF, Video, Audio, and OCR.
- **Clarity**: Use of dark mode, consistent spacing, and soft elevation to reduce cognitive load.
- **Real-time**: Leverages Convex for instantaneous status updates during document ingestion.
