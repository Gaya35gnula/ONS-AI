from __future__ import annotations

from typing import Iterable

from sqlalchemy.orm import Session

from backend.models.tool_catalog import ToolCatalog


DEFAULT_TOOL_CATALOG: tuple[dict[str, str], ...] = (
    # ── Communication ────────────────────────────────────────────────────────
    {"key": "slack", "name": "Slack", "category": "communication", "auth_type": "oauth2", "description": "Workspace messaging and collaboration.", "status": "active"},
    {"key": "microsoft-teams", "name": "Microsoft Teams", "category": "communication", "auth_type": "oauth2", "description": "Teams channels, messages, and meetings.", "status": "active"},
    {"key": "discord", "name": "Discord", "category": "communication", "auth_type": "oauth2", "description": "Discord servers, channels, and messages.", "status": "active"},
    {"key": "zoom", "name": "Zoom", "category": "communication", "auth_type": "oauth2", "description": "Zoom meetings, recordings, and participants.", "status": "active"},
    {"key": "google-meet", "name": "Google Meet", "category": "communication", "auth_type": "oauth2", "description": "Schedule and manage Google Meet calls.", "status": "active"},
    {"key": "gmail", "name": "Gmail", "category": "communication", "auth_type": "oauth2", "description": "Gmail inbox, send, search, and labels.", "status": "active"},
    {"key": "outlook-mail", "name": "Outlook Mail", "category": "communication", "auth_type": "oauth2", "description": "Outlook inbox, send, and calendar.", "status": "active"},
    {"key": "telegram", "name": "Telegram", "category": "communication", "auth_type": "api_key", "description": "Telegram bot messages and notifications.", "status": "active"},
    {"key": "twilio", "name": "Twilio", "category": "communication", "auth_type": "api_key", "description": "SMS, WhatsApp, and voice via Twilio.", "status": "active"},
    {"key": "sendgrid", "name": "SendGrid", "category": "communication", "auth_type": "api_key", "description": "Transactional and marketing email via SendGrid.", "status": "active"},
    # ── Project & Task Management ────────────────────────────────────────────
    {"key": "jira", "name": "Jira", "category": "project_management", "auth_type": "oauth2", "description": "Jira issues, sprints, and projects.", "status": "active"},
    {"key": "asana", "name": "Asana", "category": "project_management", "auth_type": "oauth2", "description": "Asana tasks, projects, and workspaces.", "status": "active"},
    {"key": "trello", "name": "Trello", "category": "project_management", "auth_type": "oauth2", "description": "Trello boards, lists, and cards.", "status": "active"},
    {"key": "clickup", "name": "ClickUp", "category": "project_management", "auth_type": "oauth2", "description": "ClickUp tasks, spaces, and docs.", "status": "active"},
    {"key": "linear", "name": "Linear", "category": "project_management", "auth_type": "oauth2", "description": "Linear issues, cycles, and projects.", "status": "active"},
    {"key": "monday", "name": "Monday.com", "category": "project_management", "auth_type": "oauth2", "description": "Monday boards, items, and automations.", "status": "active"},
    {"key": "wrike", "name": "Wrike", "category": "project_management", "auth_type": "oauth2", "description": "Wrike tasks, folders, and projects.", "status": "active"},
    {"key": "basecamp", "name": "Basecamp", "category": "project_management", "auth_type": "oauth2", "description": "Basecamp projects, to-dos, and messages.", "status": "active"},
    {"key": "teamwork", "name": "Teamwork", "category": "project_management", "auth_type": "oauth2", "description": "Teamwork tasks and project management.", "status": "active"},
    {"key": "smartsheet", "name": "Smartsheet", "category": "project_management", "auth_type": "oauth2", "description": "Smartsheet sheets, rows, and automations.", "status": "active"},
    # ── Customer Support ─────────────────────────────────────────────────────
    {"key": "zendesk", "name": "Zendesk", "category": "customer_support", "auth_type": "oauth2", "description": "Zendesk tickets, agents, and help articles.", "status": "active"},
    {"key": "freshdesk", "name": "Freshdesk", "category": "customer_support", "auth_type": "api_key", "description": "Freshdesk tickets, contacts, and agents.", "status": "active"},
    {"key": "intercom", "name": "Intercom", "category": "customer_support", "auth_type": "oauth2", "description": "Intercom conversations, contacts, and bots.", "status": "active"},
    {"key": "help-scout", "name": "Help Scout", "category": "customer_support", "auth_type": "oauth2", "description": "Help Scout conversations and mailboxes.", "status": "active"},
    {"key": "zoho-desk", "name": "Zoho Desk", "category": "customer_support", "auth_type": "oauth2", "description": "Zoho Desk tickets and departments.", "status": "active"},
    {"key": "drift", "name": "Drift", "category": "customer_support", "auth_type": "oauth2", "description": "Drift conversations and lead capture.", "status": "active"},
    {"key": "livechat", "name": "LiveChat", "category": "customer_support", "auth_type": "api_key", "description": "LiveChat chats, agents, and reports.", "status": "active"},
    {"key": "tidio", "name": "Tidio", "category": "customer_support", "auth_type": "api_key", "description": "Tidio live chat and chatbot.", "status": "active"},
    # ── CRM & Sales ──────────────────────────────────────────────────────────
    {"key": "salesforce", "name": "Salesforce", "category": "crm_sales", "auth_type": "oauth2", "description": "Salesforce leads, contacts, and opportunities.", "status": "active"},
    {"key": "hubspot", "name": "HubSpot", "category": "crm_sales", "auth_type": "oauth2", "description": "HubSpot CRM contacts, deals, and pipelines.", "status": "active"},
    {"key": "zoho-crm", "name": "Zoho CRM", "category": "crm_sales", "auth_type": "oauth2", "description": "Zoho CRM leads, accounts, and contacts.", "status": "active"},
    {"key": "pipedrive", "name": "Pipedrive", "category": "crm_sales", "auth_type": "oauth2", "description": "Pipedrive deals, pipelines, and activities.", "status": "active"},
    {"key": "freshsales", "name": "Freshsales", "category": "crm_sales", "auth_type": "api_key", "description": "Freshsales contacts, deals, and tasks.", "status": "active"},
    {"key": "close", "name": "Close", "category": "crm_sales", "auth_type": "api_key", "description": "Close CRM leads, contacts, and activities.", "status": "active"},
    {"key": "insightly", "name": "Insightly", "category": "crm_sales", "auth_type": "api_key", "description": "Insightly contacts, projects, and opportunities.", "status": "active"},
    # ── Finance & Payments ───────────────────────────────────────────────────
    {"key": "stripe", "name": "Stripe", "category": "finance_payments", "auth_type": "api_key", "description": "Stripe payments, subscriptions, and invoices.", "status": "active"},
    {"key": "paypal", "name": "PayPal", "category": "finance_payments", "auth_type": "oauth2", "description": "PayPal payments and transactions.", "status": "active"},
    {"key": "razorpay", "name": "Razorpay", "category": "finance_payments", "auth_type": "api_key", "description": "Razorpay payments and payouts.", "status": "active"},
    {"key": "quickbooks", "name": "QuickBooks", "category": "finance_payments", "auth_type": "oauth2", "description": "QuickBooks invoices, expenses, and reports.", "status": "active"},
    {"key": "xero", "name": "Xero", "category": "finance_payments", "auth_type": "oauth2", "description": "Xero accounting, invoices, and bank feeds.", "status": "active"},
    {"key": "wise", "name": "Wise", "category": "finance_payments", "auth_type": "oauth2", "description": "Wise international transfers and balances.", "status": "active"},
    {"key": "bill", "name": "Bill.com", "category": "finance_payments", "auth_type": "oauth2", "description": "Bill.com AP/AR automation and payments.", "status": "active"},
    # ── Development Tools ────────────────────────────────────────────────────
    {"key": "github", "name": "GitHub", "category": "development", "auth_type": "oauth2", "description": "GitHub repos, issues, PRs, and actions.", "status": "active"},
    {"key": "gitlab", "name": "GitLab", "category": "development", "auth_type": "oauth2", "description": "GitLab projects, issues, and pipelines.", "status": "active"},
    {"key": "bitbucket", "name": "Bitbucket", "category": "development", "auth_type": "oauth2", "description": "Bitbucket repos, PRs, and pipelines.", "status": "active"},
    {"key": "docker", "name": "Docker", "category": "development", "auth_type": "api_key", "description": "Docker Hub repositories and images.", "status": "active"},
    {"key": "kubernetes", "name": "Kubernetes", "category": "development", "auth_type": "api_key", "description": "Kubernetes clusters, deployments, and pods.", "status": "active"},
    {"key": "postman", "name": "Postman", "category": "development", "auth_type": "api_key", "description": "Postman collections and API testing.", "status": "active"},
    {"key": "sentry", "name": "Sentry", "category": "development", "auth_type": "api_key", "description": "Sentry error tracking and performance.", "status": "active"},
    # ── File Storage & Docs ──────────────────────────────────────────────────
    {"key": "google-drive", "name": "Google Drive", "category": "file_storage", "auth_type": "oauth2", "description": "Google Drive files, folders, and sheets.", "status": "active"},
    {"key": "dropbox", "name": "Dropbox", "category": "file_storage", "auth_type": "oauth2", "description": "Dropbox files, folders, and sharing.", "status": "active"},
    {"key": "notion", "name": "Notion", "category": "file_storage", "auth_type": "oauth2", "description": "Notion pages, databases, and blocks.", "status": "active"},
    {"key": "confluence", "name": "Confluence", "category": "file_storage", "auth_type": "oauth2", "description": "Confluence spaces, pages, and content.", "status": "active"},
    {"key": "box", "name": "Box", "category": "file_storage", "auth_type": "oauth2", "description": "Box files, folders, and collaboration.", "status": "active"},
    {"key": "airtable", "name": "Airtable", "category": "file_storage", "auth_type": "api_key", "description": "Airtable bases, tables, and records.", "status": "active"},
    # ── Database & Data ──────────────────────────────────────────────────────
    {"key": "postgres", "name": "PostgreSQL", "category": "database", "auth_type": "database", "description": "PostgreSQL queries and schema inspection.", "status": "active"},
    {"key": "mongodb", "name": "MongoDB", "category": "database", "auth_type": "database", "description": "MongoDB collections and document queries.", "status": "active"},
    {"key": "snowflake", "name": "Snowflake", "category": "database", "auth_type": "api_key", "description": "Snowflake queries and warehouse management.", "status": "active"},
    {"key": "bigquery", "name": "BigQuery", "category": "database", "auth_type": "oauth2", "description": "Google BigQuery datasets and queries.", "status": "active"},
    {"key": "redis", "name": "Redis", "category": "database", "auth_type": "api_key", "description": "Redis key-value operations.", "status": "active"},
    {"key": "elasticsearch", "name": "Elasticsearch", "category": "database", "auth_type": "api_key", "description": "Elasticsearch search and index operations.", "status": "active"},
    # ── Marketing Tools ──────────────────────────────────────────────────────
    {"key": "mailchimp", "name": "Mailchimp", "category": "marketing", "auth_type": "oauth2", "description": "Mailchimp campaigns, lists, and automations.", "status": "active"},
    {"key": "hubspot-marketing", "name": "HubSpot Marketing", "category": "marketing", "auth_type": "oauth2", "description": "HubSpot marketing campaigns, emails, and analytics.", "status": "active"},
    {"key": "google-ads", "name": "Google Ads", "category": "marketing", "auth_type": "oauth2", "description": "Google Ads campaigns and performance.", "status": "active"},
    {"key": "facebook-ads", "name": "Facebook Ads", "category": "marketing", "auth_type": "oauth2", "description": "Meta Ads campaigns and audiences.", "status": "active"},
    {"key": "semrush", "name": "SEMrush", "category": "marketing", "auth_type": "api_key", "description": "SEMrush keyword research and SEO data.", "status": "active"},
    {"key": "ahrefs", "name": "Ahrefs", "category": "marketing", "auth_type": "api_key", "description": "Ahrefs backlinks, keywords, and site audits.", "status": "active"},
    # ── Automation & Integration ─────────────────────────────────────────────
    {"key": "zapier", "name": "Zapier", "category": "automation", "auth_type": "api_key", "description": "Trigger and manage Zapier workflows.", "status": "active"},
    {"key": "make", "name": "Make", "category": "automation", "auth_type": "api_key", "description": "Make (Integromat) scenarios and automations.", "status": "active"},
    {"key": "n8n", "name": "n8n", "category": "automation", "auth_type": "api_key", "description": "n8n workflow automation and webhooks.", "status": "active"},
    {"key": "ifttt", "name": "IFTTT", "category": "automation", "auth_type": "api_key", "description": "IFTTT applets and automation triggers.", "status": "active"},
    {"key": "workato", "name": "Workato", "category": "automation", "auth_type": "api_key", "description": "Workato enterprise automation and integrations.", "status": "active"},
)


def seed_tool_catalog(db: Session, rows: Iterable[dict[str, str]] = DEFAULT_TOOL_CATALOG) -> int:
    created = 0
    for row in rows:
        key = (row.get("key") or "").strip().lower()
        if not key:
            continue

        existing = db.query(ToolCatalog).filter(ToolCatalog.key == key).first()
        if existing:
            continue

        db.add(
            ToolCatalog(
                key=key,
                name=(row.get("name") or key.title()).strip(),
                category=(row.get("category") or "other").strip(),
                auth_type=(row.get("auth_type") or "api_key").strip(),
                description=(row.get("description") or f"{key} connector").strip(),
                status=(row.get("status") or "active").strip(),
                icon_url=(row.get("icon_url") or None),
            )
        )
        created += 1

    if created:
        db.commit()
    return created
