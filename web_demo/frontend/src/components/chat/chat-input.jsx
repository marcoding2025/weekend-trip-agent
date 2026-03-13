import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PaperPlaneIcon } from "@radix-ui/react-icons";

export function ChatInput({ onSendMessage, isDisabled = false }) {
  const [input, setInput] = useState("");

  const handleSend = () => {
    if (input.trim()) {
      onSendMessage(input);
      setInput("");
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="relative w-[750px]">
      <Input
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="输入想法，可以随时打断"
        className="input-base-styles py-6 rounded-2xl bg-white/80 backdrop-blur-sm dark:bg-[hsl(var(--input))] shadow-sm"
        disabled={isDisabled}
      />
      <Button 
        onClick={handleSend} 
        disabled={!input.trim() || isDisabled}
        className="absolute right-2 top-1/2 -translate-y-1/2 h-8 w-8 rounded-full p-0"
        size="icon"
        variant="ghost"
      >
        <PaperPlaneIcon className="h-4 w-4" />
      </Button>
    </div>
  );
} 