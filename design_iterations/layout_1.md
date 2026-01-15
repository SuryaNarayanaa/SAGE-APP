# SAGE Frontend Layout Design v1

## Core UI Components

**Sidebar (Left)**
- **Brand**: SAGE logo (lucide `Brain` icon + text)
- **Primary Nav**:
  - Dashboard (Home icon)
  - Knowledge Base (Folder icon)
  - Ask SAGE (MessageSquare icon)
  - Insights (LineChart icon)
- **Secondary Nav**:
  - Settings (Settings icon)
  - Help (HelpCircle icon)
- **User Profile**: Avatar + Name + Logout

**Main Content Area**
- **Header**:
  - Contextual title (e.g., "Ask SAGE")
  - Quick Actions: Upload button (Plus icon), Search
  - User Controls: Theme toggle, Notifications
- **Content Panes** (Dynamic):
  - **Dashboard**: Stats cards, Recent activity, Quick upload.
  - **Knowledge Base**: Table of documents, upload status, file management.
  - **Ask SAGE**: Chat interface with a focus on citations and sources.
  - **Insights**: Graph visualization and entity relationship explorer.

## Layout Structure

Desktop (1024px+):
┌─────────────────────────────────────────────────────────────────┐
│ [Logo]         │  [Search...]         [🔔] [🌓] [👤]           │
│                │------------------------------------------------│
│ [Nav]          │                                                │
│ - Dashboard    │  [Dynamic Page Header]                         │
│ - Documents    │  ----------------------------------------------│
│ - Ask SAGE     │                                                │
│ - Insights     │  [Main Content Content Area]                   │
│                │                                                │
│                │  ┌────────────┐  ┌────────────┐  ┌────────────┐│
│ [Settings]     │  │ Stat Card  │  │ Stat Card  │  │ Stat Card  ││
│ [Logout]       │  └────────────┘  └────────────┘  └────────────┘│
│                │                                                │
│                │  ┌──────────────────────────────────────────┐  │
│                │  │                                          │  │
│                │  │          Main View (e.g. Chat)           │  │
│                │  │                                          │  │
│                │  └──────────────────────────────────────────┘  │
└────────────────┴────────────────────────────────────────────────┘

Mobile (< 768px):
┌────────────────────────────────┐
│ [☰]   SAGE      [Upload]   [👤] │
├────────────────────────────────┤
│                                │
│  [Dynamic Page Header]         │
│                                │
├────────────────────────────────┤
│                                │
│  [Main Content Area]           │
│                                │
└────────────────────────────────┘

## Design Choices
- **Theme**: Modern Dark (Linear-style) using OKLCH colors.
- **Components**: shadcn/ui for consistent, accessible elements.
- **Icons**: Lucide React for professional, stroke-based iconography.
- **Responsiveness**: Sidebar collapses to a hamburger menu on mobile.
