"""
UNIVERSAL TOOL REGISTRY
Central registry for ALL tools the LLM brain can use.

Each tool definition tells the LLM:
  - What the tool does (description)
  - How to call it (method, endpoint, params)
  - Risk level (low/medium/high/critical)
  - Provider (for Nango proxy routing)

Adding a new tool = adding a dict here. Nothing else changes.

CATEGORIES — the LLM thinks in capabilities, not APIs:
  communication  → gmail, outlook, slack, discord, teams, twilio, sendgrid, mailchimp, intercom, freshdesk, zendesk
  project        → jira, asana, trello, clickup, linear, notion, confluence
  storage        → google_drive, dropbox, s3
  crm            → salesforce, hubspot, zoho_crm
  finance        → stripe, paypal, wise, xero, quickbooks
  ecommerce      → shopify
  scheduling     → calendly, zoom
  dev            → github, gitlab, bitbucket
  analytics      → mixpanel, amplitude, segment, powerbi
  database       → postgres, mongodb, snowflake, firebase, supabase
  documents      → google_sheets, airtable
  infra          → webhooks, http
  knowledge      → (RAG / internal knowledge base)
"""
from __future__ import annotations
from typing import Any, Dict, List, Literal

ToolType = Literal["nango", "custom", "rag"]

# ── CAPABILITY GROUPS ────────────────────────────────────────────
# The LLM should think: "I need to manage a task → project tools → jira"

TOOL_CATEGORIES: Dict[str, List[str]] = {
    "communication": ["gmail", "outlook", "slack", "discord", "teams", "twilio", "sendgrid", "mailchimp", "intercom", "freshdesk", "zendesk"],
    "project":       ["jira", "asana", "trello", "clickup", "linear", "notion", "confluence"],
    "storage":       ["google_drive", "dropbox", "s3"],
    "crm":           ["salesforce", "hubspot", "zoho_crm"],
    "finance":       ["stripe", "paypal", "wise", "xero", "quickbooks"],
    "ecommerce":     ["shopify"],
    "scheduling":    ["calendly", "zoom"],
    "dev":           ["github", "gitlab", "bitbucket"],
    "analytics":     ["mixpanel", "amplitude", "segment", "powerbi"],
    "database":      ["postgres", "mongodb", "snowflake", "firebase", "supabase"],
    "documents":     ["google_sheets", "airtable"],
    "infra":         ["webhook"],
    "knowledge":     ["knowledge"],
}

# Reverse lookup: provider → category
PROVIDER_TO_CATEGORY: Dict[str, str] = {}
for _cat, _providers in TOOL_CATEGORIES.items():
    for _p in _providers:
        PROVIDER_TO_CATEGORY[_p] = _cat

TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {

    # ══ PROJECT ══════════════════════════════════════════
    # ── JIRA ─────────────────────────────────────────────
    "jira.get_issues": {
        "type": "nango", "provider": "jira", "method": "GET",
        "endpoint": "/rest/api/3/search",
        "description": "Search and retrieve Jira issues using JQL",
        "risk": "low", "requires_cloud_id": True,
        "params": {
            "jql":        {"type": "string",  "required": False, "description": "JQL query string"},
            "maxResults": {"type": "integer", "required": False, "description": "Max results"},
            "startAt":    {"type": "integer", "required": False, "description": "Pagination offset"},
        },
    },
    "jira.create_issue": {
        "type": "nango", "provider": "jira", "method": "POST",
        "endpoint": "/rest/api/3/issue",
        "description": "Create a new Jira issue",
        "risk": "low", "requires_cloud_id": True,
        "params": {
            "project":     {"type": "string", "required": True,  "description": "Project key"},
            "summary":     {"type": "string", "required": True,  "description": "Issue summary"},
            "description": {"type": "string", "required": False, "description": "Issue description"},
            "issuetype":   {"type": "string", "required": True,  "description": "Bug, Task, Story, etc."},
            "priority":    {"type": "string", "required": False, "description": "Priority level"},
        },
    },
    "jira.update_issue": {
        "type": "nango", "provider": "jira", "method": "PUT",
        "endpoint": "/rest/api/3/issue/{issueIdOrKey}",
        "description": "Update an existing Jira issue",
        "risk": "medium", "requires_cloud_id": True,
        "params": {
            "issueIdOrKey": {"type": "string", "required": True,  "description": "Issue ID or key"},
            "summary":      {"type": "string", "required": False, "description": "New summary"},
            "description":  {"type": "string", "required": False, "description": "New description"},
        },
    },
    "jira.get_projects": {
        "type": "nango", "provider": "jira", "method": "GET",
        "endpoint": "/rest/api/3/project",
        "description": "List all Jira projects",
        "risk": "low", "requires_cloud_id": True, "params": {},
    },
    "jira.add_comment": {
        "type": "nango", "provider": "jira", "method": "POST",
        "endpoint": "/rest/api/3/issue/{issueIdOrKey}/comment",
        "description": "Add a comment to a Jira issue",
        "risk": "low", "requires_cloud_id": True,
        "params": {
            "issueIdOrKey": {"type": "string", "required": True, "description": "Issue key"},
            "body":         {"type": "string", "required": True, "description": "Comment body"},
        },
    },
    "jira.transition_issue": {
        "type": "nango", "provider": "jira", "method": "POST",
        "endpoint": "/rest/api/3/issue/{issueIdOrKey}/transitions",
        "description": "Transition a Jira issue to a new status",
        "risk": "medium", "requires_cloud_id": True,
        "params": {
            "issueIdOrKey": {"type": "string", "required": True, "description": "Issue key"},
            "transitionId": {"type": "string", "required": True, "description": "Transition ID"},
        },
    },
    "jira.assign_issue": {
        "type": "nango", "provider": "jira", "method": "PUT",
        "endpoint": "/rest/api/3/issue/{issueIdOrKey}/assignee",
        "description": "Assign a Jira issue to a user",
        "risk": "medium", "requires_cloud_id": True,
        "params": {
            "issueIdOrKey": {"type": "string", "required": True, "description": "Issue key"},
            "accountId":    {"type": "string", "required": True, "description": "Assignee account ID"},
        },
    },

    # ══ COMMUNICATION ════════════════════════════════════
    # ── SLACK ────────────────────────────────────────────
    "slack.send_message": {
        "type": "nango", "provider": "slack", "method": "POST",
        "endpoint": "/chat.postMessage",
        "description": "Send a message to a Slack channel",
        "risk": "medium",
        "params": {
            "channel":   {"type": "string", "required": True,  "description": "Channel ID or name"},
            "text":      {"type": "string", "required": True,  "description": "Message text"},
            "thread_ts": {"type": "string", "required": False, "description": "Thread timestamp for replies"},
        },
    },
    "slack.list_channels": {
        "type": "nango", "provider": "slack", "method": "GET",
        "endpoint": "/conversations.list",
        "description": "List Slack channels", "risk": "low",
        "params": {
            "exclude_archived": {"type": "boolean", "required": False, "description": "Exclude archived"},
            "limit":            {"type": "integer", "required": False, "description": "Max channels"},
        },
    },
    "slack.get_channel_history": {
        "type": "nango", "provider": "slack", "method": "GET",
        "endpoint": "/conversations.history",
        "description": "Get message history from a Slack channel", "risk": "low",
        "params": {
            "channel": {"type": "string",  "required": True,  "description": "Channel ID"},
            "limit":   {"type": "integer", "required": False, "description": "Max messages"},
        },
    },
    "slack.list_users": {
        "type": "nango", "provider": "slack", "method": "GET",
        "endpoint": "/users.list",
        "description": "List all Slack workspace users", "risk": "low",
        "params": {"limit": {"type": "integer", "required": False, "description": "Max users"}},
    },

    # ── GMAIL ────────────────────────────────────────────
    "gmail.read_emails": {
        "type": "nango", "provider": "google-mail", "method": "GET",
        "endpoint": "/gmail/v1/users/me/messages",
        "description": "Read emails from Gmail inbox", "risk": "low",
        "params": {
            "q":          {"type": "string",  "required": False, "description": "Gmail search query (e.g. is:unread)"},
            "maxResults": {"type": "integer", "required": False, "description": "Max emails to return"},
        },
    },
    "gmail.send_email": {
        "type": "nango", "provider": "google-mail", "method": "POST",
        "endpoint": "/gmail/v1/users/me/messages/send",
        "description": "Send an email via Gmail", "risk": "high",
        "params": {
            "to":      {"type": "string", "required": True,  "description": "Recipient email"},
            "subject": {"type": "string", "required": True,  "description": "Email subject"},
            "body":    {"type": "string", "required": True,  "description": "Email body"},
            "cc":      {"type": "string", "required": False, "description": "CC recipients"},
            "bcc":     {"type": "string", "required": False, "description": "BCC recipients"},
        },
    },
    "gmail.get_email": {
        "type": "nango", "provider": "google-mail", "method": "GET",
        "endpoint": "/gmail/v1/users/me/messages/{messageId}",
        "description": "Get a specific email by ID", "risk": "low",
        "params": {"messageId": {"type": "string", "required": True, "description": "Email message ID"}},
    },
    "gmail.reply_email": {
        "type": "nango", "provider": "google-mail", "method": "POST",
        "endpoint": "/gmail/v1/users/me/messages/send",
        "description": "Reply to an email thread", "risk": "medium",
        "params": {
            "threadId":  {"type": "string", "required": True, "description": "Thread ID to reply to"},
            "messageId": {"type": "string", "required": True, "description": "Message ID being replied to"},
            "body":      {"type": "string", "required": True, "description": "Reply body"},
        },
    },
    "gmail.search_emails": {
        "type": "nango", "provider": "google-mail", "method": "GET",
        "endpoint": "/gmail/v1/users/me/messages",
        "description": "Search Gmail using query syntax", "risk": "low",
        "params": {
            "q":          {"type": "string",  "required": True,  "description": "Gmail search query"},
            "maxResults": {"type": "integer", "required": False, "description": "Max results"},
        },
    },

    # ── NOTION ───────────────────────────────────────────
    "notion.search": {
        "type": "nango", "provider": "notion", "method": "POST",
        "endpoint": "/v1/search",
        "description": "Search Notion pages and databases", "risk": "low",
        "params": {
            "query":  {"type": "string", "required": False, "description": "Search query"},
            "filter": {"type": "object", "required": False, "description": "Filter by object type"},
        },
    },
    "notion.create_page": {
        "type": "nango", "provider": "notion", "method": "POST",
        "endpoint": "/v1/pages",
        "description": "Create a new Notion page", "risk": "medium",
        "params": {
            "parent":     {"type": "object", "required": True, "description": "Parent page or database"},
            "properties": {"type": "object", "required": True, "description": "Page properties"},
        },
    },
    "notion.get_page": {
        "type": "nango", "provider": "notion", "method": "GET",
        "endpoint": "/v1/pages/{pageId}",
        "description": "Get a Notion page by ID", "risk": "low",
        "params": {"pageId": {"type": "string", "required": True, "description": "Page ID"}},
    },
    "notion.update_page": {
        "type": "nango", "provider": "notion", "method": "PATCH",
        "endpoint": "/v1/pages/{pageId}",
        "description": "Update a Notion page", "risk": "medium",
        "params": {
            "pageId":     {"type": "string", "required": True,  "description": "Page ID"},
            "properties": {"type": "object", "required": False, "description": "Updated properties"},
        },
    },
    "notion.query_database": {
        "type": "nango", "provider": "notion", "method": "POST",
        "endpoint": "/v1/databases/{databaseId}/query",
        "description": "Query a Notion database", "risk": "low",
        "params": {
            "databaseId": {"type": "string", "required": True,  "description": "Database ID"},
            "filter":     {"type": "object", "required": False, "description": "Query filter"},
            "sorts":      {"type": "array",  "required": False, "description": "Sort order"},
        },
    },

    # ══ STORAGE ══════════════════════════════════════════
    # ── GOOGLE DRIVE ─────────────────────────────────────
    "gdrive.list_files": {
        "type": "nango", "provider": "google-drive", "method": "GET",
        "endpoint": "/drive/v3/files",
        "description": "List files in Google Drive", "risk": "low",
        "params": {
            "q":        {"type": "string",  "required": False, "description": "Search query"},
            "pageSize": {"type": "integer", "required": False, "description": "Max files"},
        },
    },
    "gdrive.upload_file": {
        "type": "nango", "provider": "google-drive", "method": "POST",
        "endpoint": "/upload/drive/v3/files",
        "description": "Upload a file to Google Drive", "risk": "medium",
        "params": {
            "name":     {"type": "string", "required": True,  "description": "File name"},
            "mimeType": {"type": "string", "required": False, "description": "MIME type"},
        },
    },
    "gdrive.get_file": {
        "type": "nango", "provider": "google-drive", "method": "GET",
        "endpoint": "/drive/v3/files/{fileId}",
        "description": "Get file metadata from Google Drive", "risk": "low",
        "params": {"fileId": {"type": "string", "required": True, "description": "File ID"}},
    },
    "gdrive.create_folder": {
        "type": "nango", "provider": "google-drive", "method": "POST",
        "endpoint": "/drive/v3/files",
        "description": "Create a folder in Google Drive", "risk": "low",
        "params": {
            "name":    {"type": "string", "required": True, "description": "Folder name"},
            "parents": {"type": "array",  "required": False, "description": "Parent folder IDs"},
        },
    },

    # ══ DOCUMENTS ════════════════════════════════════════
    # ── GOOGLE SHEETS ────────────────────────────────────
    "google_sheets.get_values": {
        "type": "nango", "provider": "google-sheets", "method": "GET",
        "endpoint": "/v4/spreadsheets/{spreadsheetId}/values/{range}",
        "description": "Read values from a Google Sheet", "risk": "low",
        "params": {
            "spreadsheetId": {"type": "string", "required": True, "description": "Spreadsheet ID"},
            "range":         {"type": "string", "required": True, "description": "Cell range (e.g. Sheet1!A1:D10)"},
        },
    },
    "google_sheets.update_values": {
        "type": "nango", "provider": "google-sheets", "method": "PUT",
        "endpoint": "/v4/spreadsheets/{spreadsheetId}/values/{range}",
        "description": "Write values to a Google Sheet", "risk": "medium",
        "params": {
            "spreadsheetId": {"type": "string", "required": True,  "description": "Spreadsheet ID"},
            "range":         {"type": "string", "required": True,  "description": "Cell range"},
            "values":        {"type": "array",  "required": True,  "description": "2D array of values"},
        },
    },
    "google_sheets.create_spreadsheet": {
        "type": "nango", "provider": "google-sheets", "method": "POST",
        "endpoint": "/v4/spreadsheets",
        "description": "Create a new Google Spreadsheet", "risk": "low",
        "params": {"title": {"type": "string", "required": True, "description": "Spreadsheet title"}},
    },

    # ══ CRM / SALES ══════════════════════════════════════
    # ── SALESFORCE ───────────────────────────────────────
    "salesforce.query": {
        "type": "nango", "provider": "salesforce", "method": "GET",
        "endpoint": "/services/data/v57.0/query",
        "description": "Execute a SOQL query", "risk": "low",
        "params": {"q": {"type": "string", "required": True, "description": "SOQL query string"}},
    },
    "salesforce.create_lead": {
        "type": "nango", "provider": "salesforce", "method": "POST",
        "endpoint": "/services/data/v57.0/sobjects/Lead",
        "description": "Create a new Salesforce lead", "risk": "medium",
        "params": {
            "Company":  {"type": "string", "required": True,  "description": "Company name"},
            "LastName": {"type": "string", "required": True,  "description": "Last name"},
            "Email":    {"type": "string", "required": False, "description": "Email"},
        },
    },
    "salesforce.create_contact": {
        "type": "nango", "provider": "salesforce", "method": "POST",
        "endpoint": "/services/data/v57.0/sobjects/Contact",
        "description": "Create a new Salesforce contact", "risk": "medium",
        "params": {
            "LastName": {"type": "string", "required": True,  "description": "Last name"},
            "Email":    {"type": "string", "required": False, "description": "Email"},
        },
    },
    "salesforce.create_opportunity": {
        "type": "nango", "provider": "salesforce", "method": "POST",
        "endpoint": "/services/data/v57.0/sobjects/Opportunity",
        "description": "Create a Salesforce opportunity", "risk": "medium",
        "params": {
            "Name":      {"type": "string", "required": True, "description": "Opportunity name"},
            "StageName": {"type": "string", "required": True, "description": "Sales stage"},
            "CloseDate": {"type": "string", "required": True, "description": "Expected close date"},
        },
    },
    "salesforce.get_record": {
        "type": "nango", "provider": "salesforce", "method": "GET",
        "endpoint": "/services/data/v57.0/sobjects/{sobject}/{id}",
        "description": "Get a Salesforce record by ID", "risk": "low",
        "params": {
            "sobject": {"type": "string", "required": True, "description": "Object type"},
            "id":      {"type": "string", "required": True, "description": "Record ID"},
        },
    },

    # ── HUBSPOT ──────────────────────────────────────────
    "hubspot.get_contacts": {
        "type": "nango", "provider": "hubspot", "method": "GET",
        "endpoint": "/crm/v3/objects/contacts",
        "description": "Get HubSpot contacts", "risk": "low",
        "params": {"limit": {"type": "integer", "required": False, "description": "Max contacts"}},
    },
    "hubspot.create_contact": {
        "type": "nango", "provider": "hubspot", "method": "POST",
        "endpoint": "/crm/v3/objects/contacts",
        "description": "Create a HubSpot contact", "risk": "medium",
        "params": {
            "email":     {"type": "string", "required": True,  "description": "Email"},
            "firstname": {"type": "string", "required": False, "description": "First name"},
            "lastname":  {"type": "string", "required": False, "description": "Last name"},
        },
    },
    "hubspot.create_deal": {
        "type": "nango", "provider": "hubspot", "method": "POST",
        "endpoint": "/crm/v3/objects/deals",
        "description": "Create a HubSpot deal", "risk": "medium",
        "params": {
            "dealname":  {"type": "string", "required": True,  "description": "Deal name"},
            "amount":    {"type": "string", "required": False, "description": "Deal amount"},
            "dealstage": {"type": "string", "required": False, "description": "Deal stage"},
        },
    },
    "hubspot.get_deals": {
        "type": "nango", "provider": "hubspot", "method": "GET",
        "endpoint": "/crm/v3/objects/deals",
        "description": "Get HubSpot deals", "risk": "low",
        "params": {"limit": {"type": "integer", "required": False, "description": "Max deals"}},
    },
    "hubspot.create_company": {
        "type": "nango", "provider": "hubspot", "method": "POST",
        "endpoint": "/crm/v3/objects/companies",
        "description": "Create a HubSpot company", "risk": "medium",
        "params": {
            "name":   {"type": "string", "required": True,  "description": "Company name"},
            "domain": {"type": "string", "required": False, "description": "Company domain"},
        },
    },

    # ── ZENDESK ──────────────────────────────────────────
    "zendesk.list_tickets": {
        "type": "nango", "provider": "zendesk", "method": "GET",
        "endpoint": "/api/v2/tickets",
        "description": "List Zendesk support tickets", "risk": "low",
        "params": {"per_page": {"type": "integer", "required": False, "description": "Tickets per page"}},
    },
    "zendesk.create_ticket": {
        "type": "nango", "provider": "zendesk", "method": "POST",
        "endpoint": "/api/v2/tickets",
        "description": "Create a Zendesk ticket", "risk": "low",
        "params": {
            "subject":     {"type": "string", "required": True,  "description": "Ticket subject"},
            "description": {"type": "string", "required": True,  "description": "Ticket body"},
            "priority":    {"type": "string", "required": False, "description": "Priority"},
        },
    },
    "zendesk.update_ticket": {
        "type": "nango", "provider": "zendesk", "method": "PUT",
        "endpoint": "/api/v2/tickets/{ticketId}",
        "description": "Update a Zendesk ticket", "risk": "medium",
        "params": {
            "ticketId": {"type": "string", "required": True,  "description": "Ticket ID"},
            "status":   {"type": "string", "required": False, "description": "New status"},
            "priority": {"type": "string", "required": False, "description": "New priority"},
            "comment":  {"type": "string", "required": False, "description": "Add comment"},
        },
    },
    "zendesk.get_ticket": {
        "type": "nango", "provider": "zendesk", "method": "GET",
        "endpoint": "/api/v2/tickets/{ticketId}",
        "description": "Get a specific Zendesk ticket", "risk": "low",
        "params": {"ticketId": {"type": "string", "required": True, "description": "Ticket ID"}},
    },

    # ── TEAMS ────────────────────────────────────────────
    "teams.send_message": {
        "type": "nango", "provider": "microsoft-teams", "method": "POST",
        "endpoint": "/v1.0/teams/{teamId}/channels/{channelId}/messages",
        "description": "Send a message to a Teams channel", "risk": "medium",
        "params": {
            "teamId":    {"type": "string", "required": True, "description": "Team ID"},
            "channelId": {"type": "string", "required": True, "description": "Channel ID"},
            "content":   {"type": "string", "required": True, "description": "Message content"},
        },
    },
    "teams.list_channels": {
        "type": "nango", "provider": "microsoft-teams", "method": "GET",
        "endpoint": "/v1.0/teams/{teamId}/channels",
        "description": "List channels in a Team", "risk": "low",
        "params": {"teamId": {"type": "string", "required": True, "description": "Team ID"}},
    },
    "teams.list_teams": {
        "type": "nango", "provider": "microsoft-teams", "method": "GET",
        "endpoint": "/v1.0/me/joinedTeams",
        "description": "List Teams the user belongs to", "risk": "low", "params": {},
    },

    # ── OUTLOOK ──────────────────────────────────────────
    "outlook.read_emails": {
        "type": "nango", "provider": "microsoft-outlook", "method": "GET",
        "endpoint": "/v1.0/me/messages",
        "description": "Read emails from Outlook inbox", "risk": "low",
        "params": {
            "$top":    {"type": "integer", "required": False, "description": "Max emails"},
            "$filter": {"type": "string",  "required": False, "description": "OData filter"},
        },
    },
    "outlook.send_email": {
        "type": "nango", "provider": "microsoft-outlook", "method": "POST",
        "endpoint": "/v1.0/me/sendMail",
        "description": "Send an email via Outlook", "risk": "high",
        "params": {
            "to":      {"type": "string", "required": True, "description": "Recipient email"},
            "subject": {"type": "string", "required": True, "description": "Subject"},
            "body":    {"type": "string", "required": True, "description": "Email body"},
        },
    },
    "outlook.get_email": {
        "type": "nango", "provider": "microsoft-outlook", "method": "GET",
        "endpoint": "/v1.0/me/messages/{messageId}",
        "description": "Get a specific Outlook email", "risk": "low",
        "params": {"messageId": {"type": "string", "required": True, "description": "Message ID"}},
    },

    # ── CONFLUENCE ───────────────────────────────────────
    "confluence.search": {
        "type": "nango", "provider": "confluence", "method": "GET",
        "endpoint": "/wiki/rest/api/content/search",
        "description": "Search Confluence pages", "risk": "low", "requires_cloud_id": True,
        "params": {
            "cql":   {"type": "string",  "required": True,  "description": "CQL query"},
            "limit": {"type": "integer", "required": False, "description": "Max results"},
        },
    },
    "confluence.create_page": {
        "type": "nango", "provider": "confluence", "method": "POST",
        "endpoint": "/wiki/rest/api/content",
        "description": "Create a Confluence page", "risk": "medium", "requires_cloud_id": True,
        "params": {
            "spaceKey": {"type": "string", "required": True, "description": "Space key"},
            "title":    {"type": "string", "required": True, "description": "Page title"},
            "body":     {"type": "string", "required": True, "description": "Page body (HTML)"},
        },
    },
    "confluence.get_page": {
        "type": "nango", "provider": "confluence", "method": "GET",
        "endpoint": "/wiki/rest/api/content/{pageId}",
        "description": "Get a Confluence page by ID", "risk": "low", "requires_cloud_id": True,
        "params": {"pageId": {"type": "string", "required": True, "description": "Page ID"}},
    },

    # ══ DEV / CODE ═══════════════════════════════════════
    # ── GITHUB ───────────────────────────────────────────
    "github.list_repos": {
        "type": "nango", "provider": "github", "method": "GET",
        "endpoint": "/user/repos",
        "description": "List GitHub repositories", "risk": "low",
        "params": {
            "per_page": {"type": "integer", "required": False, "description": "Results per page"},
            "sort":     {"type": "string",  "required": False, "description": "Sort by (created, updated, pushed)"},
        },
    },
    "github.create_issue": {
        "type": "nango", "provider": "github", "method": "POST",
        "endpoint": "/repos/{owner}/{repo}/issues",
        "description": "Create a GitHub issue", "risk": "low",
        "params": {
            "owner": {"type": "string", "required": True,  "description": "Repo owner"},
            "repo":  {"type": "string", "required": True,  "description": "Repo name"},
            "title": {"type": "string", "required": True,  "description": "Issue title"},
            "body":  {"type": "string", "required": False, "description": "Issue body"},
        },
    },
    "github.list_issues": {
        "type": "nango", "provider": "github", "method": "GET",
        "endpoint": "/repos/{owner}/{repo}/issues",
        "description": "List GitHub issues", "risk": "low",
        "params": {
            "owner": {"type": "string", "required": True,  "description": "Repo owner"},
            "repo":  {"type": "string", "required": True,  "description": "Repo name"},
            "state": {"type": "string", "required": False, "description": "open, closed, all"},
        },
    },
    "github.create_pr": {
        "type": "nango", "provider": "github", "method": "POST",
        "endpoint": "/repos/{owner}/{repo}/pulls",
        "description": "Create a pull request", "risk": "medium",
        "params": {
            "owner": {"type": "string", "required": True, "description": "Repo owner"},
            "repo":  {"type": "string", "required": True, "description": "Repo name"},
            "title": {"type": "string", "required": True, "description": "PR title"},
            "head":  {"type": "string", "required": True, "description": "Source branch"},
            "base":  {"type": "string", "required": True, "description": "Target branch"},
            "body":  {"type": "string", "required": False, "description": "PR description"},
        },
    },

    # ── GITLAB ───────────────────────────────────────────
    "gitlab.list_projects": {
        "type": "nango", "provider": "gitlab", "method": "GET",
        "endpoint": "/api/v4/projects",
        "description": "List GitLab projects", "risk": "low",
        "params": {"per_page": {"type": "integer", "required": False, "description": "Results per page"}},
    },
    "gitlab.create_issue": {
        "type": "nango", "provider": "gitlab", "method": "POST",
        "endpoint": "/api/v4/projects/{projectId}/issues",
        "description": "Create a GitLab issue", "risk": "low",
        "params": {
            "projectId":   {"type": "string", "required": True,  "description": "Project ID"},
            "title":       {"type": "string", "required": True,  "description": "Issue title"},
            "description": {"type": "string", "required": False, "description": "Issue description"},
        },
    },
    "gitlab.create_merge_request": {
        "type": "nango", "provider": "gitlab", "method": "POST",
        "endpoint": "/api/v4/projects/{projectId}/merge_requests",
        "description": "Create a GitLab merge request", "risk": "medium",
        "params": {
            "projectId":     {"type": "string", "required": True, "description": "Project ID"},
            "title":         {"type": "string", "required": True, "description": "MR title"},
            "source_branch": {"type": "string", "required": True, "description": "Source branch"},
            "target_branch": {"type": "string", "required": True, "description": "Target branch"},
        },
    },

    # ── ASANA ────────────────────────────────────────────
    "asana.list_tasks": {
        "type": "nango", "provider": "asana", "method": "GET",
        "endpoint": "/api/1.0/tasks",
        "description": "List Asana tasks in a project", "risk": "low",
        "params": {"project": {"type": "string", "required": True, "description": "Project GID"}},
    },
    "asana.create_task": {
        "type": "nango", "provider": "asana", "method": "POST",
        "endpoint": "/api/1.0/tasks",
        "description": "Create an Asana task", "risk": "low",
        "params": {
            "name":     {"type": "string", "required": True,  "description": "Task name"},
            "projects": {"type": "array",  "required": True,  "description": "Project GIDs"},
            "notes":    {"type": "string", "required": False, "description": "Task notes"},
            "assignee": {"type": "string", "required": False, "description": "Assignee GID or email"},
            "due_on":   {"type": "string", "required": False, "description": "Due date (YYYY-MM-DD)"},
        },
    },
    "asana.update_task": {
        "type": "nango", "provider": "asana", "method": "PUT",
        "endpoint": "/api/1.0/tasks/{taskGid}",
        "description": "Update an Asana task", "risk": "medium",
        "params": {
            "taskGid": {"type": "string", "required": True,  "description": "Task GID"},
            "name":    {"type": "string", "required": False, "description": "New name"},
            "notes":   {"type": "string", "required": False, "description": "New notes"},
        },
    },

    # ── TRELLO ───────────────────────────────────────────
    "trello.list_boards": {
        "type": "nango", "provider": "trello", "method": "GET",
        "endpoint": "/1/members/me/boards",
        "description": "List Trello boards", "risk": "low", "params": {},
    },
    "trello.create_card": {
        "type": "nango", "provider": "trello", "method": "POST",
        "endpoint": "/1/cards",
        "description": "Create a Trello card", "risk": "low",
        "params": {
            "idList": {"type": "string", "required": True,  "description": "List ID"},
            "name":   {"type": "string", "required": True,  "description": "Card name"},
            "desc":   {"type": "string", "required": False, "description": "Card description"},
        },
    },
    "trello.list_cards": {
        "type": "nango", "provider": "trello", "method": "GET",
        "endpoint": "/1/lists/{listId}/cards",
        "description": "List cards on a Trello list", "risk": "low",
        "params": {"listId": {"type": "string", "required": True, "description": "List ID"}},
    },

    # ── CLICKUP ──────────────────────────────────────────
    "clickup.list_tasks": {
        "type": "nango", "provider": "clickup", "method": "GET",
        "endpoint": "/api/v2/list/{listId}/task",
        "description": "List ClickUp tasks", "risk": "low",
        "params": {"listId": {"type": "string", "required": True, "description": "List ID"}},
    },
    "clickup.create_task": {
        "type": "nango", "provider": "clickup", "method": "POST",
        "endpoint": "/api/v2/list/{listId}/task",
        "description": "Create a ClickUp task", "risk": "low",
        "params": {
            "listId":      {"type": "string",  "required": True,  "description": "List ID"},
            "name":        {"type": "string",  "required": True,  "description": "Task name"},
            "description": {"type": "string",  "required": False, "description": "Task description"},
            "priority":    {"type": "integer", "required": False, "description": "Priority (1=urgent, 4=low)"},
        },
    },

    # ── LINEAR ───────────────────────────────────────────
    "linear.list_issues": {
        "type": "nango", "provider": "linear", "method": "POST",
        "endpoint": "/graphql",
        "description": "List Linear issues", "risk": "low",
        "params": {"query": {"type": "string", "required": False, "description": "GraphQL query override"}},
    },
    "linear.create_issue": {
        "type": "nango", "provider": "linear", "method": "POST",
        "endpoint": "/graphql",
        "description": "Create a Linear issue", "risk": "low",
        "params": {
            "title":       {"type": "string",  "required": True,  "description": "Issue title"},
            "description": {"type": "string",  "required": False, "description": "Issue description"},
            "teamId":      {"type": "string",  "required": True,  "description": "Team ID"},
            "priority":    {"type": "integer", "required": False, "description": "Priority (0-4)"},
        },
    },

    # ── DISCORD ──────────────────────────────────────────
    "discord.send_message": {
        "type": "nango", "provider": "discord", "method": "POST",
        "endpoint": "/api/v10/channels/{channelId}/messages",
        "description": "Send a message to a Discord channel", "risk": "medium",
        "params": {
            "channelId": {"type": "string", "required": True, "description": "Channel ID"},
            "content":   {"type": "string", "required": True, "description": "Message content"},
        },
    },
    "discord.list_channels": {
        "type": "nango", "provider": "discord", "method": "GET",
        "endpoint": "/api/v10/guilds/{guildId}/channels",
        "description": "List Discord channels in a server", "risk": "low",
        "params": {"guildId": {"type": "string", "required": True, "description": "Server/Guild ID"}},
    },

    # ── DROPBOX ──────────────────────────────────────────
    "dropbox.list_files": {
        "type": "nango", "provider": "dropbox", "method": "POST",
        "endpoint": "/2/files/list_folder",
        "description": "List files in a Dropbox folder", "risk": "low",
        "params": {"path": {"type": "string", "required": True, "description": "Folder path"}},
    },
    "dropbox.search_files": {
        "type": "nango", "provider": "dropbox", "method": "POST",
        "endpoint": "/2/files/search_v2",
        "description": "Search Dropbox files", "risk": "low",
        "params": {"query": {"type": "string", "required": True, "description": "Search query"}},
    },

    # ── AIRTABLE ─────────────────────────────────────────
    "airtable.list_records": {
        "type": "nango", "provider": "airtable", "method": "GET",
        "endpoint": "/v0/{baseId}/{tableName}",
        "description": "List records from an Airtable table", "risk": "low",
        "params": {
            "baseId":     {"type": "string",  "required": True,  "description": "Base ID"},
            "tableName":  {"type": "string",  "required": True,  "description": "Table name"},
            "maxRecords": {"type": "integer", "required": False, "description": "Max records"},
        },
    },
    "airtable.create_record": {
        "type": "nango", "provider": "airtable", "method": "POST",
        "endpoint": "/v0/{baseId}/{tableName}",
        "description": "Create a record in Airtable", "risk": "medium",
        "params": {
            "baseId":    {"type": "string", "required": True, "description": "Base ID"},
            "tableName": {"type": "string", "required": True, "description": "Table name"},
            "fields":    {"type": "object", "required": True, "description": "Record fields"},
        },
    },

    # ══ SCHEDULING / MEETINGS ════════════════════════════
    # ── CALENDLY ─────────────────────────────────────────
    "calendly.list_events": {
        "type": "nango", "provider": "calendly", "method": "GET",
        "endpoint": "/api/v1/users/me/events",
        "description": "List upcoming Calendly events", "risk": "low",
        "params": {
            "count":  {"type": "integer", "required": False, "description": "Max events"},
            "status": {"type": "string",  "required": False, "description": "active or canceled"},
        },
    },

    # ── ZOOM ─────────────────────────────────────────────
    "zoom.list_meetings": {
        "type": "nango", "provider": "zoom", "method": "GET",
        "endpoint": "/v2/users/me/meetings",
        "description": "List Zoom meetings", "risk": "low",
        "params": {"page_size": {"type": "integer", "required": False, "description": "Results per page"}},
    },
    "zoom.create_meeting": {
        "type": "nango", "provider": "zoom", "method": "POST",
        "endpoint": "/v2/users/me/meetings",
        "description": "Create a Zoom meeting", "risk": "medium",
        "params": {
            "topic":      {"type": "string",  "required": True,  "description": "Meeting topic"},
            "start_time": {"type": "string",  "required": False, "description": "Start time (ISO 8601)"},
            "duration":   {"type": "integer", "required": False, "description": "Duration in minutes"},
            "type":       {"type": "integer", "required": False, "description": "1=instant, 2=scheduled"},
        },
    },

    # ══ FINANCE / PAYMENTS ═══════════════════════════════
    # ── STRIPE ───────────────────────────────────────────
    "stripe.list_customers": {
        "type": "nango", "provider": "stripe", "method": "GET",
        "endpoint": "/v1/customers",
        "description": "List Stripe customers", "risk": "low",
        "params": {"limit": {"type": "integer", "required": False, "description": "Max customers"}},
    },
    "stripe.create_customer": {
        "type": "nango", "provider": "stripe", "method": "POST",
        "endpoint": "/v1/customers",
        "description": "Create a Stripe customer", "risk": "medium",
        "params": {
            "email": {"type": "string", "required": False, "description": "Customer email"},
            "name":  {"type": "string", "required": False, "description": "Customer name"},
        },
    },
    "stripe.list_invoices": {
        "type": "nango", "provider": "stripe", "method": "GET",
        "endpoint": "/v1/invoices",
        "description": "List Stripe invoices", "risk": "low",
        "params": {
            "limit":    {"type": "integer", "required": False, "description": "Max invoices"},
            "customer": {"type": "string",  "required": False, "description": "Customer ID filter"},
        },
    },
    "stripe.create_invoice": {
        "type": "nango", "provider": "stripe", "method": "POST",
        "endpoint": "/v1/invoices",
        "description": "Create a Stripe invoice", "risk": "high",
        "params": {"customer": {"type": "string", "required": True, "description": "Customer ID"}},
    },

    # ══ E-COMMERCE ═══════════════════════════════════════
    # ── SHOPIFY ──────────────────────────────────────────
    "shopify.list_products": {
        "type": "nango", "provider": "shopify", "method": "GET",
        "endpoint": "/admin/api/2024-01/products.json",
        "description": "List Shopify products", "risk": "low",
        "params": {"limit": {"type": "integer", "required": False, "description": "Max products"}},
    },
    "shopify.list_orders": {
        "type": "nango", "provider": "shopify", "method": "GET",
        "endpoint": "/admin/api/2024-01/orders.json",
        "description": "List Shopify orders", "risk": "low",
        "params": {"status": {"type": "string", "required": False, "description": "open, closed, any"}},
    },
    "shopify.create_product": {
        "type": "nango", "provider": "shopify", "method": "POST",
        "endpoint": "/admin/api/2024-01/products.json",
        "description": "Create a Shopify product", "risk": "medium",
        "params": {
            "title":     {"type": "string", "required": True,  "description": "Product title"},
            "body_html": {"type": "string", "required": False, "description": "Product description"},
            "vendor":    {"type": "string", "required": False, "description": "Vendor name"},
        },
    },

    # ── QUICKBOOKS ───────────────────────────────────────
    "quickbooks.query": {
        "type": "nango", "provider": "quickbooks", "method": "GET",
        "endpoint": "/v3/company/{companyId}/query",
        "description": "Execute a QuickBooks query", "risk": "low",
        "params": {
            "companyId": {"type": "string", "required": True, "description": "Company ID"},
            "query":     {"type": "string", "required": True, "description": "SQL-like query"},
        },
    },
    "quickbooks.create_invoice": {
        "type": "nango", "provider": "quickbooks", "method": "POST",
        "endpoint": "/v3/company/{companyId}/invoice",
        "description": "Create a QuickBooks invoice", "risk": "high",
        "params": {
            "companyId":   {"type": "string", "required": True, "description": "Company ID"},
            "CustomerRef": {"type": "object", "required": True, "description": "Customer reference"},
            "Line":        {"type": "array",  "required": True, "description": "Invoice line items"},
        },
    },

    # ── XERO ─────────────────────────────────────────────
    "xero.list_invoices": {
        "type": "nango", "provider": "xero", "method": "GET",
        "endpoint": "/api.xro/2.0/Invoices",
        "description": "List Xero invoices", "risk": "low", "params": {},
    },
    "xero.create_invoice": {
        "type": "nango", "provider": "xero", "method": "POST",
        "endpoint": "/api.xro/2.0/Invoices",
        "description": "Create a Xero invoice", "risk": "high",
        "params": {
            "Type":      {"type": "string", "required": True, "description": "ACCREC or ACCPAY"},
            "Contact":   {"type": "object", "required": True, "description": "Contact details"},
            "LineItems": {"type": "array",  "required": True, "description": "Line items"},
        },
    },
    "xero.list_contacts": {
        "type": "nango", "provider": "xero", "method": "GET",
        "endpoint": "/api.xro/2.0/Contacts",
        "description": "List Xero contacts", "risk": "low", "params": {},
    },

    # ── PAYPAL ───────────────────────────────────────────
    "paypal.list_transactions": {
        "type": "nango", "provider": "paypal", "method": "GET",
        "endpoint": "/v1/reporting/transactions",
        "description": "List PayPal transactions", "risk": "low",
        "params": {
            "start_date": {"type": "string", "required": True, "description": "Start date (ISO 8601)"},
            "end_date":   {"type": "string", "required": True, "description": "End date (ISO 8601)"},
        },
    },

    # ── WISE ─────────────────────────────────────────────
    "wise.list_transfers": {
        "type": "nango", "provider": "wise", "method": "GET",
        "endpoint": "/v1/transfers",
        "description": "List Wise transfers", "risk": "low",
        "params": {"profile": {"type": "string", "required": True, "description": "Profile ID"}},
    },
    "wise.get_balance": {
        "type": "nango", "provider": "wise", "method": "GET",
        "endpoint": "/v4/profiles/{profileId}/balances",
        "description": "Get Wise account balances", "risk": "low",
        "params": {"profileId": {"type": "string", "required": True, "description": "Profile ID"}},
    },

    # ── TWILIO ───────────────────────────────────────────
    "twilio.send_sms": {
        "type": "nango", "provider": "twilio", "method": "POST",
        "endpoint": "/2010-04-01/Accounts/{accountSid}/Messages.json",
        "description": "Send an SMS via Twilio", "risk": "high",
        "params": {
            "accountSid": {"type": "string", "required": True, "description": "Account SID"},
            "To":         {"type": "string", "required": True, "description": "Recipient phone"},
            "From":       {"type": "string", "required": True, "description": "Sender phone"},
            "Body":       {"type": "string", "required": True, "description": "SMS body"},
        },
    },

    # ── SENDGRID ─────────────────────────────────────────
    "sendgrid.send_email": {
        "type": "nango", "provider": "sendgrid", "method": "POST",
        "endpoint": "/v3/mail/send",
        "description": "Send email via SendGrid", "risk": "high",
        "params": {
            "to":      {"type": "string", "required": True, "description": "Recipient email"},
            "from":    {"type": "string", "required": True, "description": "Sender email"},
            "subject": {"type": "string", "required": True, "description": "Subject"},
            "content": {"type": "string", "required": True, "description": "Email body"},
        },
    },

    # ── MAILCHIMP ────────────────────────────────────────
    "mailchimp.list_audiences": {
        "type": "nango", "provider": "mailchimp", "method": "GET",
        "endpoint": "/3.0/lists",
        "description": "List Mailchimp audiences", "risk": "low", "params": {},
    },
    "mailchimp.add_subscriber": {
        "type": "nango", "provider": "mailchimp", "method": "POST",
        "endpoint": "/3.0/lists/{listId}/members",
        "description": "Add subscriber to Mailchimp list", "risk": "medium",
        "params": {
            "listId":        {"type": "string", "required": True,  "description": "Audience/list ID"},
            "email_address": {"type": "string", "required": True,  "description": "Subscriber email"},
            "status":        {"type": "string", "required": False, "description": "subscribed or pending"},
        },
    },

    # ── INTERCOM ─────────────────────────────────────────
    "intercom.list_contacts": {
        "type": "nango", "provider": "intercom", "method": "GET",
        "endpoint": "/contacts",
        "description": "List Intercom contacts", "risk": "low", "params": {},
    },
    "intercom.create_conversation": {
        "type": "nango", "provider": "intercom", "method": "POST",
        "endpoint": "/conversations",
        "description": "Start an Intercom conversation", "risk": "medium",
        "params": {
            "from": {"type": "object", "required": True, "description": "Sender (type + id)"},
            "body": {"type": "string", "required": True, "description": "Message body"},
        },
    },

    # ── FRESHDESK ────────────────────────────────────────
    "freshdesk.list_tickets": {
        "type": "nango", "provider": "freshdesk", "method": "GET",
        "endpoint": "/api/v2/tickets",
        "description": "List Freshdesk tickets", "risk": "low",
        "params": {"per_page": {"type": "integer", "required": False, "description": "Tickets per page"}},
    },
    "freshdesk.create_ticket": {
        "type": "nango", "provider": "freshdesk", "method": "POST",
        "endpoint": "/api/v2/tickets",
        "description": "Create a Freshdesk ticket", "risk": "low",
        "params": {
            "subject":     {"type": "string",  "required": True,  "description": "Ticket subject"},
            "description": {"type": "string",  "required": True,  "description": "Ticket body"},
            "email":       {"type": "string",  "required": True,  "description": "Requester email"},
            "priority":    {"type": "integer", "required": False, "description": "1=Low, 4=Urgent"},
        },
    },

    # ── ZOHO CRM ─────────────────────────────────────────
    "zoho.get_records": {
        "type": "nango", "provider": "zoho-crm", "method": "GET",
        "endpoint": "/crm/v2/{module}",
        "description": "Get records from a Zoho CRM module", "risk": "low",
        "params": {"module": {"type": "string", "required": True, "description": "Module (Leads, Contacts, Deals)"}},
    },
    "zoho.create_record": {
        "type": "nango", "provider": "zoho-crm", "method": "POST",
        "endpoint": "/crm/v2/{module}",
        "description": "Create a record in Zoho CRM", "risk": "medium",
        "params": {
            "module": {"type": "string", "required": True, "description": "Module name"},
            "data":   {"type": "array",  "required": True, "description": "Record data"},
        },
    },

    # ── BITBUCKET ────────────────────────────────────────
    "bitbucket.list_repos": {
        "type": "nango", "provider": "bitbucket", "method": "GET",
        "endpoint": "/2.0/repositories/{workspace}",
        "description": "List Bitbucket repositories", "risk": "low",
        "params": {"workspace": {"type": "string", "required": True, "description": "Workspace slug"}},
    },
    "bitbucket.create_issue": {
        "type": "nango", "provider": "bitbucket", "method": "POST",
        "endpoint": "/2.0/repositories/{workspace}/{repo_slug}/issues",
        "description": "Create a Bitbucket issue", "risk": "low",
        "params": {
            "workspace": {"type": "string", "required": True,  "description": "Workspace slug"},
            "repo_slug": {"type": "string", "required": True,  "description": "Repository slug"},
            "title":     {"type": "string", "required": True,  "description": "Issue title"},
            "content":   {"type": "string", "required": False, "description": "Issue body"},
        },
    },

    # ══ ANALYTICS ════════════════════════════════════════
    # ── POWER BI ─────────────────────────────────────────
    "powerbi.list_datasets": {
        "type": "nango", "provider": "power-bi", "method": "GET",
        "endpoint": "/v1.0/myorg/datasets",
        "description": "List Power BI datasets", "risk": "low", "params": {},
    },
    "powerbi.refresh_dataset": {
        "type": "nango", "provider": "power-bi", "method": "POST",
        "endpoint": "/v1.0/myorg/datasets/{datasetId}/refreshes",
        "description": "Trigger a Power BI dataset refresh", "risk": "medium",
        "params": {"datasetId": {"type": "string", "required": True, "description": "Dataset ID"}},
    },

    # ── SEGMENT ──────────────────────────────────────────
    "segment.track": {
        "type": "nango", "provider": "segment", "method": "POST",
        "endpoint": "/v1/track",
        "description": "Track an event in Segment", "risk": "low",
        "params": {
            "userId":     {"type": "string", "required": True,  "description": "User ID"},
            "event":      {"type": "string", "required": True,  "description": "Event name"},
            "properties": {"type": "object", "required": False, "description": "Event properties"},
        },
    },
    "segment.identify": {
        "type": "nango", "provider": "segment", "method": "POST",
        "endpoint": "/v1/identify",
        "description": "Identify a user in Segment", "risk": "low",
        "params": {
            "userId": {"type": "string", "required": True,  "description": "User ID"},
            "traits": {"type": "object", "required": False, "description": "User traits"},
        },
    },

    # ── MIXPANEL ─────────────────────────────────────────
    "mixpanel.track": {
        "type": "nango", "provider": "mixpanel", "method": "POST",
        "endpoint": "/track",
        "description": "Track an event in Mixpanel", "risk": "low",
        "params": {
            "event":      {"type": "string", "required": True,  "description": "Event name"},
            "properties": {"type": "object", "required": False, "description": "Event properties"},
        },
    },

    # ── AMPLITUDE ────────────────────────────────────────
    "amplitude.track": {
        "type": "nango", "provider": "amplitude", "method": "POST",
        "endpoint": "/2/httpapi",
        "description": "Track an event in Amplitude", "risk": "low",
        "params": {
            "user_id":          {"type": "string", "required": True,  "description": "User ID"},
            "event_type":       {"type": "string", "required": True,  "description": "Event type"},
            "event_properties": {"type": "object", "required": False, "description": "Event properties"},
        },
    },

    # ══ DATABASE / DATA ══════════════════════════════════
    # ── POSTGRES ─────────────────────────────────────────
    "postgres.query": {
        "type": "custom", "provider": "postgres", "method": "POST", "url": "",
        "description": "Run a read-only SQL query on connected PostgreSQL database", "risk": "low",
        "params": {"query": {"type": "string", "required": True, "description": "SQL query (SELECT only)"}},
    },
    "postgres.list_tables": {
        "type": "custom", "provider": "postgres", "method": "POST", "url": "",
        "description": "List tables in connected PostgreSQL database", "risk": "low", "params": {},
    },

    # ── MONGODB ──────────────────────────────────────────
    "mongodb.find": {
        "type": "custom", "provider": "mongodb", "method": "POST", "url": "",
        "description": "Find documents in a MongoDB collection", "risk": "low",
        "params": {
            "collection": {"type": "string",  "required": True,  "description": "Collection name"},
            "filter":     {"type": "object",  "required": False, "description": "Query filter"},
            "limit":      {"type": "integer", "required": False, "description": "Max documents"},
        },
    },
    "mongodb.insert": {
        "type": "custom", "provider": "mongodb", "method": "POST", "url": "",
        "description": "Insert documents into a MongoDB collection", "risk": "medium",
        "params": {
            "collection": {"type": "string", "required": True, "description": "Collection name"},
            "documents":  {"type": "array",  "required": True, "description": "Documents to insert"},
        },
    },

    # ── AWS S3 ───────────────────────────────────────────
    "aws_s3.list_objects": {
        "type": "custom", "provider": "aws-s3", "method": "GET", "url": "",
        "description": "List objects in an S3 bucket", "risk": "low",
        "params": {
            "bucket": {"type": "string", "required": True,  "description": "Bucket name"},
            "prefix": {"type": "string", "required": False, "description": "Key prefix"},
        },
    },
    "aws_s3.get_object": {
        "type": "custom", "provider": "aws-s3", "method": "GET", "url": "",
        "description": "Get an object from S3", "risk": "low",
        "params": {
            "bucket": {"type": "string", "required": True, "description": "Bucket name"},
            "key":    {"type": "string", "required": True, "description": "Object key"},
        },
    },

    # ── FIREBASE ─────────────────────────────────────────
    "firebase.get_document": {
        "type": "custom", "provider": "firebase", "method": "GET", "url": "",
        "description": "Get a Firestore document", "risk": "low",
        "params": {
            "collection": {"type": "string", "required": True, "description": "Collection path"},
            "documentId": {"type": "string", "required": True, "description": "Document ID"},
        },
    },
    "firebase.set_document": {
        "type": "custom", "provider": "firebase", "method": "POST", "url": "",
        "description": "Create or overwrite a Firestore document", "risk": "medium",
        "params": {
            "collection": {"type": "string", "required": True,  "description": "Collection path"},
            "documentId": {"type": "string", "required": False, "description": "Document ID"},
            "data":       {"type": "object", "required": True,  "description": "Document data"},
        },
    },

    # ── SUPABASE ─────────────────────────────────────────
    "supabase.query": {
        "type": "custom", "provider": "supabase", "method": "GET", "url": "",
        "description": "Query a Supabase table", "risk": "low",
        "params": {
            "table":  {"type": "string", "required": True,  "description": "Table name"},
            "select": {"type": "string", "required": False, "description": "Columns to select"},
            "filter": {"type": "string", "required": False, "description": "Filter expression"},
        },
    },
    "supabase.insert": {
        "type": "custom", "provider": "supabase", "method": "POST", "url": "",
        "description": "Insert rows into a Supabase table", "risk": "medium",
        "params": {
            "table": {"type": "string", "required": True, "description": "Table name"},
            "rows":  {"type": "array",  "required": True, "description": "Rows to insert"},
        },
    },

    # ── SNOWFLAKE ────────────────────────────────────────
    "snowflake.query": {
        "type": "custom", "provider": "snowflake", "method": "POST", "url": "",
        "description": "Run a SQL query on Snowflake", "risk": "low",
        "params": {
            "query":     {"type": "string", "required": True,  "description": "SQL query"},
            "warehouse": {"type": "string", "required": False, "description": "Warehouse name"},
        },
    },

    # ══ INFRA / GENERIC ══════════════════════════════════
    # ── WEBHOOKS ─────────────────────────────────────────
    "webhook.send": {
        "type": "custom", "provider": "webhook", "method": "POST", "url": "",
        "description": "Send data to a webhook URL", "risk": "medium",
        "params": {
            "url":     {"type": "string", "required": True,  "description": "Webhook URL"},
            "payload": {"type": "object", "required": True,  "description": "JSON payload"},
            "headers": {"type": "object", "required": False, "description": "Custom headers"},
        },
    },

    # ══ KNOWLEDGE ════════════════════════════════════════
    # ── RAG / KNOWLEDGE ──────────────────────────────────
    "knowledge.search": {
        "type": "rag",
        "description": "Search employee knowledge base using RAG",
        "params": {
            "query": {"type": "string",  "required": True,  "description": "Search query"},
            "limit": {"type": "integer", "required": False, "description": "Max results"},
        },
    },
    "knowledge.summary": {
        "type": "rag",
        "description": "Get summary of knowledge base contents",
        "params": {},
    },
}


# ── helpers ──────────────────────────────────────────────────────

def get_tool_definition(tool_name: str) -> Dict[str, Any]:
    tool = TOOL_REGISTRY.get(tool_name)
    if not tool:
        raise ValueError(f"Tool '{tool_name}' not found in registry")
    return tool


def list_tools_by_type(tool_type: ToolType) -> List[str]:
    return [n for n, t in TOOL_REGISTRY.items() if t["type"] == tool_type]


def list_tools_by_provider(provider: str) -> List[str]:
    return [n for n, t in TOOL_REGISTRY.items() if t.get("provider") == provider]


def list_tools_by_category(category: str) -> List[str]:
    """Return all tool names belonging to a capability category."""
    providers = TOOL_CATEGORIES.get(category, [])
    return [n for n, t in TOOL_REGISTRY.items() if t.get("provider") in providers]


def get_category_for_provider(provider: str) -> str:
    """Return the capability category for a provider (e.g. 'jira' → 'project')."""
    return PROVIDER_TO_CATEGORY.get(provider, "unknown")


def get_tools_for_llm() -> List[Dict[str, Any]]:
    """Format registry for LLM consumption — includes category info."""
    result = []
    for name, tool in TOOL_REGISTRY.items():
        provider = tool.get("provider", "")
        params = []
        for pname, pinfo in (tool.get("params") or {}).items():
            params.append({
                "name": pname,
                "type": pinfo.get("type", "string"),
                "required": pinfo.get("required", False),
                "description": pinfo.get("description", ""),
            })
        result.append({
            "name": name,
            "description": tool.get("description", ""),
            "parameters": params,
            "tool_type": tool["type"],
            "provider": provider,
            "category": PROVIDER_TO_CATEGORY.get(provider, "unknown"),
        })
    return result


def validate_tool_params(tool_name: str, params: Dict[str, Any]) -> tuple[bool, str]:
    tool = get_tool_definition(tool_name)
    for pname, pinfo in (tool.get("params") or {}).items():
        if pinfo.get("required", False) and pname not in params:
            return False, f"Missing required parameter: {pname}"
    return True, ""


def get_providers() -> List[str]:
    """Return list of unique providers."""
    return sorted({t.get("provider", "") for t in TOOL_REGISTRY.values() if t.get("provider")})


def get_categories() -> Dict[str, List[str]]:
    """Return the full category → providers mapping."""
    return dict(TOOL_CATEGORIES)


def count_tools() -> int:
    return len(TOOL_REGISTRY)
