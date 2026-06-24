export interface VocRow {
  id?: number;
  account_name: string;
  csm: string;
  pm: string;
  health: string;
  issue_feature_request: string;
  acv: number | null;
  renewal_date: string | null;
  type_bug_enhancement: string;
  priority: string;
  business_impact: string;
  support_ticket_number: string;
  jira_ticket_number: string;
  status: string;
  next_steps: string;
  resolution_eta: string | null;
  customers_affected: string;
  notes_from_the_meeting: string;
  product_teams_feedback: string;
  product_discovery_needed: string;
  not_considering_this_for_the_next_6_months_reason: string;
  current_status: string;
  created_at?: string;
  updated_at?: string;
}

export const VOC_FIELDS: {
  key: keyof VocRow;
  label: string;
  type: "text" | "number" | "date" | "select" | "textarea";
  options?: string[];
  required?: boolean;
  tableVisible?: boolean;
}[] = [
  { key: "account_name", label: "Account Name", type: "text", required: true, tableVisible: true },
  { key: "csm", label: "CSM", type: "text", tableVisible: true },
  { key: "pm", label: "PM", type: "text", tableVisible: true },
  {
    key: "health",
    label: "Health",
    type: "select",
    options: ["Green", "Yellow", "Red"],
    tableVisible: true,
  },
  { key: "issue_feature_request", label: "Issue / Feature Request", type: "textarea", required: true, tableVisible: true },
  { key: "acv", label: "ACV", type: "number", tableVisible: true },
  { key: "renewal_date", label: "Renewal Date", type: "date", tableVisible: true },
  {
    key: "type_bug_enhancement",
    label: "Type",
    type: "select",
    options: ["Bug", "Enhancement"],
    tableVisible: true,
  },
  {
    key: "priority",
    label: "Priority",
    type: "select",
    options: ["Critical", "High", "Medium", "Low"],
    tableVisible: true,
  },
  { key: "business_impact", label: "Business Impact", type: "textarea" },
  { key: "support_ticket_number", label: "Support Ticket #", type: "text", tableVisible: true },
  { key: "jira_ticket_number", label: "JIRA Ticket #", type: "text", tableVisible: true },
  {
    key: "status",
    label: "Status",
    type: "select",
    options: ["Open", "In Progress", "Resolved", "Closed", "Won't Fix"],
    tableVisible: true,
  },
  { key: "next_steps", label: "Next Steps", type: "textarea" },
  { key: "resolution_eta", label: "Resolution ETA", type: "date" },
  { key: "customers_affected", label: "Customers Affected", type: "text" },
  { key: "notes_from_the_meeting", label: "Notes from the Meeting", type: "textarea" },
  { key: "product_teams_feedback", label: "Product Team's Feedback", type: "textarea" },
  {
    key: "product_discovery_needed",
    label: "Product Discovery Needed?",
    type: "select",
    options: ["Yes", "No", "TBD"],
  },
  {
    key: "not_considering_this_for_the_next_6_months_reason",
    label: "Not Considering (Next 6 Mo) - Reason",
    type: "textarea",
  },
  {
    key: "current_status",
    label: "Current Status",
    type: "text",
    tableVisible: true,
  },
];
