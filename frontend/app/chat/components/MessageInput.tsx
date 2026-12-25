import React from "react";
import { Button, Input } from "antd";

interface MessageInputProps {
  input: string;
  setInput: (value: string) => void;
  handleSend: () => void;
  isStreaming: boolean;
}

const MessageInput: React.FC<MessageInputProps> = ({ input, setInput, handleSend, isStreaming }) => {
  return (
    <div className="p-4 border-t">
      <div className="flex gap-2 items-center">
        <Input.TextArea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Send a message..."
          // Enter sends, Shift+Enter or Ctrl+Enter adds a line. While an input method composes a word, Enter confirms it.
          onKeyDown={(e) => {
            if (e.key !== "Enter" || e.shiftKey || e.nativeEvent.isComposing) return;
            e.preventDefault();
            if (e.ctrlKey) setInput(input + "\n");
            else handleSend();
          }}
          maxLength={4000}
          className="flex-1 min-h-[80px] p-3 rounded-lg border border-gray-300 focus:border-blue-500 focus:ring-blue-500 transition-colors"
          autoSize={{ minRows: 3, maxRows: 5 }}
        />
        <Button
          type="primary"
          className="h-24 px-6 rounded-lg font-semibold shadow-md"
          onClick={handleSend}
          disabled={!input.trim() || isStreaming}
        >
          {isStreaming ? "generating..." : "send"}
        </Button>
      </div>
    </div>
  );
};

export default MessageInput;