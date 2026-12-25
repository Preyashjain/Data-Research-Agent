// Chat message type
export interface Message {
  id: string;
  type: "user" | "ai" | "tool";
  content: string;
  toolCall?: { calls: any[] };
  error?: string; // why the answer failed
}

// A chat in the list on the left
export interface Session {
  threadId: string;
  name: string;
  lastUpdated: number;
  agentId?: string; // missing in chats that were saved by older versions
}
