import React, { useState, useRef, useEffect } from "react";
import { v4 as uuidv4 } from "uuid";
import MessageInput from "../components/MessageInput";
import { useLayoutContext } from '../../layout-context';
import { openChat, startSession, useIsStreaming, useMessages, useThreadId } from '../chatStore';
import { streamAnswer } from '../streamAnswer';
import MessageBubble from '../components/MessageBubble';

const ChatComponent: React.FC = () => {
  const [input, setInput] = useState("");
  const messagesEndRef = useRef(null);
  const { agentId } = useLayoutContext();
  const threadId = useThreadId();
  const messages = useMessages(threadId);
  const isStreaming = useIsStreaming(threadId);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => scrollToBottom(), [messages]);

  const handleSend = () => {
    const question = input.trim();
    if (!question || isStreaming) return;

    setInput("");
    const chatId = threadId ?? uuidv4();
    startSession(chatId, question, agentId);
    if (!threadId) openChat(chatId);
    streamAnswer(chatId, agentId, question);
  };

  return (
    <div className="h-full flex flex-col">
      <div className="chat-messages overflow-y-auto p-4 flex-1 min-h-0">
        {messages.length === 0 && (
          <div className="flex flex-col justify-center items-center min-h-full text-gray-600 space-y-2">
            <div className="text-2xl font-medium">Data Research Agent</div>
            <div className="text-base text-center">
              Ask about revenue, cost, profit, customers or conversion rates from 2023 to 2025, or about how this agent works.
            </div>
          </div>
        )}
        {messages.map((msg, i) => (
          <MessageBubble key={msg.id} message={msg} isStreaming={isStreaming && i === messages.length - 1} />
        ))}
        <div ref={messagesEndRef} />
      </div>
      <MessageInput
        input={input}
        setInput={setInput}
        handleSend={handleSend}
        isStreaming={isStreaming}
      />
    </div>
  );
};

export default ChatComponent;
