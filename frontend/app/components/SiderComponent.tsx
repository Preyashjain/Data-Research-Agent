import React, { useState } from 'react';
import { Layout, Menu } from 'antd';
import NewChatButton from './NewChatButton';
import { useThreadId } from '../chat/chatStore'

interface SiderComponentProps {
  collapsed: boolean | null;
  onCollapse: (collapsed: boolean) => void;
  handlerNewChat: () => void;
  items: Array<{ key: string; label: React.ReactNode }>;
  onSelectSession: (key: string) => void;
}

const { Sider } = Layout;

const SiderComponent: React.FC<SiderComponentProps> = ({ 
  collapsed, 
  onCollapse, 
  handlerNewChat, 
  items,
  onSelectSession
}) => {
  const threadId = useThreadId()
  // On a phone the list opens over the chat, and closes again after a choice
  const [isPhone, setIsPhone] = useState(false)
  const closeOnPhone = () => {
    if (isPhone) onCollapse(true)
  }

  return (
    <>
    {isPhone && !collapsed && <div className="fixed inset-0 z-10 bg-black/40" onClick={closeOnPhone} />}
    <Sider
      collapsible
      collapsed={collapsed ?? false}
      onCollapse={onCollapse}
      breakpoint="md"
      onBreakpoint={setIsPhone}
      collapsedWidth={isPhone ? 0 : 80}
      trigger={isPhone ? null : undefined}
      width={200}
      className={`max-md:fixed max-md:inset-y-0 max-md:z-20 ${collapsed === null ? 'max-md:hidden' : ''}`}
    >
      {!collapsed && (
        <div className="logo flex items-center justify-center h-16 text-white text-lg">
          Data Research Agent
        </div>
      )}
      <NewChatButton collapsed={collapsed} onClick={() => { handlerNewChat(); closeOnPhone(); }} />
      {!collapsed && (
        <Menu
          theme="dark"
          className="max-h-[calc(100vh-180px)] overflow-y-auto"
          selectedKeys={threadId ? [threadId] : []}
          mode="inline"
          items={items}
          onClick={({ key }) => {
            onSelectSession(key);
            closeOnPhone();
          }}
        />
      )}
    </Sider>
    </>
  );
};

export default SiderComponent;