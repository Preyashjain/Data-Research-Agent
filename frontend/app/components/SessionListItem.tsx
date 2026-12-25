import React from 'react';
import { Dropdown, Button } from 'antd';
import { EllipsisOutlined } from '@ant-design/icons';
import { Session } from '../chat/types/chat.types';

interface SessionListItemProps {
  session: Session;
  onDelete: (threadId: string) => void;
}

const SessionListItem: React.FC<SessionListItemProps> = ({ session, onDelete }) => {
  return (
    <div className="flex items-center gap-2 w-full min-w-0 flex-1 overflow-visible">
      <span className="flex-1 truncate min-w-0" title={session.name}>
        {session.name}
      </span>
      {/* Clicks in here are not meant to open the chat */}
      <span className="flex-none" onClick={(e) => e.stopPropagation()}>
        <Dropdown
          className="shrink-0 w-6 ml-2 flex-none"
          menu={{ items: [{ key: "delete", label: "DELETE", onClick: () => onDelete(session.threadId) }] }}
          trigger={["click"]}
        >
          <Button
            aria-label={`Options for ${session.name}`}
            icon={<EllipsisOutlined />}
            shape="circle"
            size="small"
            style={{ flexShrink: 0, backgroundColor: "transparent", color: "#fff" }}
          />
        </Dropdown>
      </span>
    </div>
  );
};

export default SessionListItem;