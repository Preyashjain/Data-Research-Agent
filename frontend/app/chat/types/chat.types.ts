// Chat message type
export interface Message {
  id: string;
  type: "user" | "ai" | "tool";
  content: string;
  toolCall?: { calls: any[] };
  error?: string; // why the answer failed
}

// Chat component props
export interface ChatComponentProps {
  threadId: string;
}