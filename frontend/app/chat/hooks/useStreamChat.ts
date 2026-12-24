import type { Dispatch, SetStateAction } from "react";
import { Message } from "../types/chat.types";

interface UseStreamChatProps {
  currentThreadId: string;
  agentId: string;
  setMessages: Dispatch<SetStateAction<Message[]>>;
  isStreaming: boolean;
  setIsStreaming: (value: boolean) => void;
}


export const useStreamChat = ({
  currentThreadId,
  agentId,
  setMessages,
  isStreaming,
  setIsStreaming,
}: UseStreamChatProps) => {
  const handleStream = async (input: string) => {
    if (!input.trim() || isStreaming) return;
    setIsStreaming(true);

    const newUserMessage: Message = {
      id: `user_${Date.now()}`,
      type: "user",
      content: input,
    };
    const newAiMessage: Message = {
      id: `ai_${Date.now()}`,
      type: "ai",
      content: "",
    };
    setMessages((prev: Message[]) => [...prev, newUserMessage, newAiMessage]);

    const showError = (error: string) =>
      setMessages((prev) =>
        prev.map((msg) => (msg.id === newAiMessage.id ? { ...msg, error } : msg))
      );

    try {
      const requestMsg = {
        thread_id: currentThreadId,
        role: "user",
        message: input,
        agent_id: agentId,
      };

      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestMsg),
      });
      if (!response.ok) {
        showError(`The backend returned an error (HTTP ${response.status}). Its log has the details.`);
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
                handleTokenData(data.content);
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
      setIsStreaming(false);
    }
  };

  const handleMessageData = (content: any) => {
    if (content.type === "ai" && content.tool_calls.length > 0) {
      setMessages((prev) =>{
        var addCalls = []
        const calls = prev[prev.length - 1].toolCall?.calls || []
        const toolCalls = content.tool_calls;
        if(calls.length === 0){
          addCalls = toolCalls;
        }else{
          calls.map((call) => {
            for (const toolCall of toolCalls) {
              if (call.id != toolCall.id) {
                if(addCalls.find((c) => c.id === toolCall.id) == null){
                  addCalls.push(toolCall);
                }
              }
            }
          });
        }
        return prev.map((msg, i) =>
          i === prev.length - 1
            ? {
                ...msg,
                toolCall: { ...msg.toolCall, calls: [...(msg?.toolCall?.calls || []), ...addCalls] },
              }
            : msg
        )
      }
      );
    }else if (content.type === "ai" && content.content) {
      setMessages((prev) =>
        prev.map((msg, i) =>
          i === prev.length - 1 ? { ...msg, content: content.content } : msg
        )
      );
    }
    if (content.type === "tool") {
      setMessages((prev) => {
        const updatedCalls = prev[prev.length - 1].toolCall.calls.map((call) =>
          call.id === content.tool_call_id
            ? { ...call, result: content.content }
            : call
        );
        return prev.map((msg, i) =>
          i === prev.length - 1
            ? {
                ...msg,
                toolCall: { ...msg.toolCall, calls: [...updatedCalls] },
              }
            : msg
        );
      });
    }
  };

  const handleTokenData = (token: string) => {
    setMessages((prev) =>
      prev.map((msg, i) =>
        i === prev.length - 1 ? { ...msg, content: msg.content + token } : msg
      )
    );
  };


  return { handleStream };
};
