"use client";

import "@ant-design/v5-patch-for-react-19"; // antd 5 needs this on React 19, before antd itself
import React from "react";

import { AntdRegistry } from "@ant-design/nextjs-registry"; // sends antd's styles along with the page
import { Layout } from "antd";
import { useState } from "react";
import { BarsOutlined } from "@ant-design/icons";
import "./globals.css";
import { LayoutContext } from "./layout-context";
import { deleteSession, getSessions, openChat, useSessions, useThreadId } from "./chat/chatStore";
import SessionListItem from './components/SessionListItem';
import AgentSelector from './components/AgentSelector';
import SiderComponent from './components/SiderComponent';

const { Header, Content } = Layout;

  // Since ReactNode may not be imported correctly, use the more generic type 'any' instead
export default function RootLayout({ children }: { children: any }) {
  const [collapsed, setCollapsed] = useState<boolean | null>(null); // null until the screen width is known
  const [newChatAgentId, setNewChatAgentId] = useState("data-research-agent");
  const sessions = useSessions();
  const threadId = useThreadId();
  const agentId = sessions.find((session) => session.threadId === threadId)?.agentId ?? newChatAgentId;

  // delete session
  const handleDeleteSession = (delThreadId: string) => {
    deleteSession(delThreadId);
    if (delThreadId === threadId) {
      openChat(getSessions().at(-1)?.threadId ?? null);
    }
  };

  const selectAgent = (value: string) => {
    setNewChatAgentId(value);
    openChat(null);
  };

  const items = [...sessions].reverse().map((session) => ({
    key: session.threadId,
    label: <SessionListItem session={session} onDelete={handleDeleteSession} />,
  }));

  return (
    <LayoutContext.Provider value={{ agentId }}>
      <html lang="en">
        <title>Data Research Agent</title>
        <body>
          <AntdRegistry layer>
            <Layout hasSider className="h-dvh">
              <SiderComponent
                collapsed={collapsed}
                onCollapse={setCollapsed}
                handlerNewChat={() => openChat(null)}
                items={items}
                onSelectSession={openChat}
              />
              <Layout>
                <Header className="bg-white p-0 flex flex-nowrap">
                  <BarsOutlined
                    onClick={() => setCollapsed(!collapsed)}
                    className="ml-4 text-xl"
                  />
                  <div className="flex items-center ml-8 max-sm:ml-4 flex-none shrink-0">
                    <span className="text-base font-semibold max-sm:hidden">Data Research Agent</span>
                    <AgentSelector value={agentId} onChange={selectAgent} />
                  </div>
                </Header>
                <Content className="m-4 p-6 max-sm:m-0 max-sm:p-2 bg-white flex flex-col">
                  <div className="mb-4 max-sm:hidden rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
                    <div className="font-semibold mb-1">Architecture</div>
                    <div>LangGraph • LangChain • Python • FastAPI • SQLite • Next.js</div>
                  </div>
                  <div className="flex-1 min-h-0">{children}</div>
                </Content>
              </Layout>
            </Layout>
          </AntdRegistry>
        </body>
      </html>
    </LayoutContext.Provider>
  );
}
