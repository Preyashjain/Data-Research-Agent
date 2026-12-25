import { Message } from "./types/chat.types";
import { getMessages, setStreaming, updateMessages } from "./chatStore";

// Deployed, the UI and the API share one address. Locally, .env.local says where the backend is.
const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "/api";

const httpError = (status: number) =>
  status === 429
    ? "Too many questions in a short time. Wait a few minutes, then try again."
    : `The backend returned an error (HTTP ${status}). Its log has the details.`;

/** Send a question and add the answer to its chat while it arrives, also when another chat is open by then. */
export const streamAnswer = async (threadId: string, agentId: string, question: string) => {
  // The server remembers nothing, so it gets the conversation with every question
  const history = getMessages(threadId)
    .filter((msg) => msg.content && msg.type !== "tool")
    .map((msg) => ({ type: msg.type === "user" ? "human" : "ai", content: msg.content }));

  const newUserMessage: Message = {
    id: `user_${Date.now()}`,
    type: "user",
    content: question,
  };
  const newAiMessage: Message = {
    id: `ai_${Date.now()}`,
    type: "ai",
    content: "",
  };
  setStreaming(threadId, true);
  updateMessages(threadId, (messages) => [...messages, newUserMessage, newAiMessage]);

  const updateAnswer = (update: (answer: Message) => Message) =>
    updateMessages(threadId, (messages) =>
      messages.map((msg) => (msg.id === newAiMessage.id ? update(msg) : msg))
    );
  const showError = (error: string) => updateAnswer((answer) => ({ ...answer, error }));

  const handleMessageData = (content: any) => {
    if (content.type === "ai" && content.tool_calls.length > 0) {
      updateAnswer((answer) => {
        const calls = answer.toolCall?.calls || [];
        const newCalls = content.tool_calls.filter((call) => !calls.some((known) => known.id === call.id));
        return { ...answer, toolCall: { calls: [...calls, ...newCalls] } };
      });
    } else if (content.type === "ai" && content.content) {
      updateAnswer((answer) => ({ ...answer, content: content.content }));
    } else if (content.type === "tool") {
      updateAnswer((answer) => ({
        ...answer,
        toolCall: {
          calls: (answer.toolCall?.calls || []).map((call) =>
            call.id === content.tool_call_id ? { ...call, result: content.content } : call
          ),
        },
      }));
    }
  };

  try {
    const response = await fetch(`${API_BASE_URL}/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: question, history, agent_id: agentId }),
    });
    if (!response.ok) {
      showError(httpError(response.status));
      return;
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let unfinishedLine = "";
    let ended = false;

    while (!ended) {
      const { done, value } = await reader.read();
      if (done) throw new Error("The stream closed before the end event.");
      // One event can arrive in two chunks, so keep the last line until the rest of it is here.
      const lines = (unfinishedLine + decoder.decode(value, { stream: true })).split("\n");
      unfinishedLine = lines.pop();

      lines.forEach((line) => {
        if (line.startsWith("data: ")) {
          const data = JSON.parse(line.replace("data: ", ""));
          switch (data.type) {
            case "message":
              handleMessageData(data.content);
              break;
            case "token":
              updateAnswer((answer) => ({ ...answer, content: answer.content + data.content }));
              break;
            case "error":
              showError(data.content);
              break;
            case "end":
              ended = true;
              reader.cancel();
              break;
          }
        }
      });
    }
  } catch (error) {
    console.error("Request failed:", error);
    showError("The connection to the backend failed. Check that the backend is running, then try again.");
  } finally {
    setStreaming(threadId, false);
  }
};
