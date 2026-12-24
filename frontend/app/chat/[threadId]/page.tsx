"use client";

import React from "react";
import ChatComponent from "../components/ChatComponent";

interface Props {
  params: Promise<{ threadId: string }>;
}

export default function ChatPage({ params }: Props) {
  return (
    <ChatComponent
      threadId={React.use(params).threadId}
    />
  );
}
