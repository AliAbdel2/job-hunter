# 🧠 Your Idea (Structured)

### 🎯 Goal

- Build an **AI agent for job searching and application management**
- Focus on **LinkedIn + Swiss job platforms**
- Automate discovery, preparation, organization, and tracking

---

### 🔎 Job Search & Collection

- The agent searches for job opportunities across:
  - LinkedIn
  - Swiss job websites (jobs.ch, jobup.ch, etc.)

- It filters jobs based on:
  - Your CV
  - Skills
  - Preferences (location, role, salary, language)
  - Personal situation (visa, experience level)

---

### 🧾 Application Preparation

- The agent:
  - Analyzes the application process
  - Prepares:
    - Tailored CV
    - Motivation letter

  - Stores data in:
    - Word documents
    - Excel sheets

- You:
  - Review everything before applying (and then I apply not the agent)
  - Can request edits or improvements

---

### 📊 Job Tracking System

- The agent maintains an **Excel tracker** containing:
  - Job title, company, link
  - Status (not applied, applied, interview, rejected)
  - Application tracking link
  - CV & motivation letter paths
  - Notes and follow-ups

---

### 📁 File Organization

- For each job, a **dedicated folder** is created:
  - Job description
  - Company summary
  - Tailored CV
  - Motivation letter
  - Contacts / notes (possible email to be sent to the CTO)

---

### ⏱️ Automation & Notifications

- Runs **every hour** (in the future)
- Detects new opportunities
- Filters:
  - Already applied jobs
  - Jobs you rejected

- Sends **email summaries** with: (in the future)
  - New matches
  - Prepared applications

---

### 🏢 Company Research

- For each job, the agent:
  - Creates a **company summary (Word doc)**
  - Includes:
    - Company overview
    - Key people (CEO, CTO, managers)
    - LinkedIn profiles
    - Contact info (if available)

---

# 🏗️ Technical Plan

## 1. Core Architecture

```plaintext
LLM Agent (brain)
        ↓
Automation Layer
        ↓
Playwright (browser) OR Browser-use
        ↓
Websites
```

---

## 2. Main Components

### 🔎 Job Discovery

- Playwright scraping OR browserUse
- Sources:
  - jobs.ch
  - jobup.ch
  - swissdevjobs
  - company career pages
  - linkedin
  - and the client can provide other sources (which I can add them into a list or array in the code)

---

### 🧠 AI Processing

- Matching jobs with CV
- Ranking opportunities
- Extracting structured data
- Generating summaries

---

### 📄 Document Generation

- Tools:
  - python-docx → Word files
  - openpyxl / pandas → Excel

---

### 📊 Database / Storage

- PostgreSQL (recommended)
- Stores:
  - jobs
  - status
  - preferences
  - history

---

### 📁 File System

- Local folders per job
- Structured naming system

---

### 📧 Notifications (In the future)

- Email via:
  - Gmail API / SMTP

- Sends:
  - new jobs
  - prepared applications

---

### ⏰ Scheduling (in the future)

- APScheduler / cron
- Runs every hour or daily

---

# 🧠 Recommended Stack

### Backend

- Python
- FastAPI
- Playwright
- Browser Use

---

### AI / Agents

- Gemini API (might use Gemini Live API because it is free)
- LangGraph

---

### Data

- PostgreSQL
- Redis (optional)

---

### Documents

- python-docx
- pandas / openpyxl

---

# 🎨 UI (for future expansion)

If you want to turn this into a product:

### Frontend

- **Next.js (React)**
- Tailwind CSS
- shadcn/ui components

---

### Features to build later

- Dashboard (job pipeline)
- Review queue
- Application editor
- Tracker visualization
- Company insights page

---
