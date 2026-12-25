"use client";

import { useSyncExternalStore } from "react";
import { usePathname } from "next/navigation";
import { Message, Session } from "./types/chat.types";

// The chats are saved in the browser's localStorage. All reads and changes go through this file, and a change
// always starts from the latest saved version, so no part of the page can overwrite a chat with an older copy.

const SESSIONS = "chatSessions";
const messagesOf = (threadId: string) => "chatMessages-" + threadId;

const NOTHING: any[] = [];
const cache = new Map<string, any[]>();
const streaming = new Set<string>();
const listeners = new Set<() => void>();

const notify = () => listeners.forEach((listener) => listener());

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
};

if (typeof window !== "undefined") {
  // Another tab changed a chat
  window.addEventListener("storage", ({ key }) => {
    if (key) cache.delete(key);
    else cache.clear();
    notify();
  });
}

const load = (key: string): any[] => {
  if (!cache.has(key)) {
    let saved = null;
    try {
      saved = JSON.parse(localStorage.getItem(key));
    } catch (e) {
      console.error("Could not read a saved chat:", e);
    }
    cache.set(key, saved ?? NOTHING);
  }
  return cache.get(key);
};

const save = (key: string, value: any[]) => {
  cache.set(key, value);
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (e) {
    // Storage is full or blocked. The chat still works until the page is closed.
    console.error("Could not save the chat:", e);
  }
  notify();
};

export const getSessions = (): Session[] => load(SESSIONS);
export const getMessages = (threadId: string): Message[] => load(messagesOf(threadId));

const hasSession = (threadId: string) => getSessions().some((session) => session.threadId === threadId);

/** Add a chat to the list, unless it is there already. */
export const startSession = (threadId: string, firstMessage: string, agentId: string) => {
  if (hasSession(threadId)) return;
  const session = { threadId, name: firstMessage.substring(0, 60), lastUpdated: Date.now(), agentId };
  save(SESSIONS, [...getSessions(), session]);
};

export const deleteSession = (threadId: string) => {
  localStorage.removeItem(messagesOf(threadId));
  cache.delete(messagesOf(threadId));
  save(SESSIONS, getSessions().filter((session) => session.threadId !== threadId));
};

export const updateMessages = (threadId: string, update: (messages: Message[]) => Message[]) => {
  // An answer can still be arriving for a chat that was just deleted
  if (hasSession(threadId)) save(messagesOf(threadId), update(getMessages(threadId)));
};

export const setStreaming = (threadId: string, isStreaming: boolean) => {
  if (isStreaming) streaming.add(threadId);
  else streaming.delete(threadId);
  notify();
};

export const useSessions = (): Session[] => useSyncExternalStore(subscribe, getSessions, () => NOTHING);

export const useMessages = (threadId: string | null): Message[] =>
  useSyncExternalStore(subscribe, () => (threadId ? getMessages(threadId) : NOTHING), () => NOTHING);

export const useIsStreaming = (threadId: string | null): boolean =>
  useSyncExternalStore(subscribe, () => streaming.has(threadId), () => false);

/** The open chat is the one in the address. Null means a new chat. */
export const useThreadId = (): string | null => usePathname().match(/^\/chat\/([^/]+)/)?.[1] ?? null;

export const openChat = (threadId: string | null) => {
  window.history.pushState(null, "", threadId ? `/chat/${threadId}` : "/chat");
};
