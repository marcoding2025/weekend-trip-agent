import React, { useRef, useEffect } from "react";
import { ChatMessage } from "./chat-message";
import { ChatInput } from "./chat-input";

export function ChatContainer({ messages, isLoading, onSendMessage }) {
  const messagesEndRef = useRef(null);
  const messagesContainerRef = useRef(null);
  
  // 滚动到最新消息
  const scrollToBottom = (behavior = isLoading ? "auto" : "smooth") => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior });
    }
  };

  // 监听消息变化和加载状态
  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  // 工具栏自动展开时的滚动处理
  const handleToolAutoExpand = () => {
    // 使用两次 requestAnimationFrame 确保在 DOM 完全更新后执行滚动
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        scrollToBottom("smooth");
      });
    });
  };

  // 检查是否有正在流式传输的消息
  const hasStreamingMessage = () => {
    return messages.some(message => message.isStreaming);
  };

  // 渲染消息列表
  const renderMessages = () => {
    return messages.map((message, index) => {
      // 获取上一条和下一条消息的信息
      const prevMessage = index > 0 ? messages[index - 1] : null;
      const nextMessage = index < messages.length - 1 ? messages[index + 1] : null;
      
      // 确定上一条和下一条消息是否是机器人
      const prevMessageIsBot = prevMessage ? prevMessage.isBot : false;
      const nextMessageIsBot = nextMessage ? nextMessage.isBot : false;
      
      return (
        <ChatMessage 
          key={`${message.id}-${index}`}
          message={message.content}
          isBot={message.isBot}
          isStreaming={message.isStreaming}
          isError={message.isError}
          messageType={message.messageType || "thinking"}
          prevMessageIsBot={prevMessageIsBot}
          nextMessageIsBot={nextMessageIsBot}
          onToolAutoExpand={handleToolAutoExpand}
        />
      );
    });
  };

  return (
    <div className="flex flex-col h-full relative">
      {/* 消息列表区域 */}
      <div className="relative flex-1">
        {/* 可滚动的消息容器 */}
        <div 
          className="absolute inset-0 overflow-y-scroll pb-[160px] dark:[--scrollbar-color:var(--scrollbar-color-dark)]"
          style={{
            '--scrollbar-color-light': 'rgba(174, 172, 169, 0.5)',  // #AEACA9 with 50% opacity
            '--scrollbar-color-dark': 'rgba(73, 73, 69, 0.5)',      // #494945 with 50% opacity
            scrollbarWidth: 'thin',
            scrollbarColor: 'var(--scrollbar-color-light) transparent'
          }}
        >
          <div className="max-w-[750px] mx-auto" ref={messagesContainerRef}>
            {renderMessages()}
            {isLoading && !hasStreamingMessage() && (
              <div className="py-4 mb-2">
                <div className="flex items-center gap-1 py-2">
                  <div className="h-1 w-1 bg-muted-foreground rounded-full animate-bounce"></div>
                  <div className="h-1 w-1 bg-muted-foreground rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
                  <div className="h-1 w-1 bg-muted-foreground rounded-full animate-bounce" style={{ animationDelay: '0.4s' }}></div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} data-messages-end />
          </div>
        </div>
      </div>

      {/* 固定在底部的输入框 */}
      <div className="absolute bottom-0 left-0 right-0">
        <div className="max-w-[760px] mx-auto pb-10">
          <ChatInput onSendMessage={onSendMessage} isDisabled={isLoading} />
        </div>
      </div>
    </div>
  );
} 