import React, { useState, useRef, useEffect } from "react";
import { ChatContainer } from "@/components/chat/chat-container";
import { DocContainer } from "@/components/doc/doc-container";
import { VersionSelector } from "@/components/doc/version-selector";
import { initSocket, sendSocketMessage, closeSocket } from "@/lib/socket";
import { parseToolCall } from "@/components/ui/tool-call-helpers";
import { extractToolName, hasToolCallJson, extractJsonPart } from "@/components/chat/chat-message";
import { FileText, ClipboardList } from "lucide-react";
import { LandingForm } from "./landing-form";

// 添加过渡动画样式
const transitionStyle = `
  @keyframes slideIn {
    from {
      transform: translateX(100%);
      opacity: 0;
    }
    to {
      transform: translateX(0);
      opacity: 1;
    }
  }

  @keyframes formFadeOut {
    from {
      transform: scale(1);
      opacity: 1;
    }
    to {
      transform: scale(0.95);
      opacity: 0;
    }
  }

  @keyframes chatFadeIn {
    0% {
      opacity: 0;
      transform: translateY(20px);
    }
    100% {
      opacity: 1;
      transform: translateY(0);
    }
  }
  
  .slide-in {
    animation: slideIn 0.4s cubic-bezier(0.4, 0, 0.2, 1) forwards;
  }

  .form-fade-out {
    animation: formFadeOut 0.4s cubic-bezier(0.4, 0, 0.2, 1) forwards;
  }

  .chat-fade-in {
    animation: chatFadeIn 0.5s cubic-bezier(0.4, 0, 0.2, 1) forwards;
  }
  
  .chat-transition {
    transition: width 0.4s cubic-bezier(0.4, 0, 0.2, 1);
  }

  .layout-container {
    position: fixed;
    inset: 0;
    background: hsl(var(--background));
  }

  .form-container {
    position: fixed;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    background: hsl(var(--background));
  }

  .doc-tab {
    display: inline-flex;
    align-items: center;
    padding: 8px 12px;
    font-size: 14px;
    font-weight: 500;
    cursor: pointer;
    border: 1px solid transparent;
    background: transparent;
    color: var(--muted-foreground);
    transition: all 0.2s;
    position: relative;
    margin-right: -1px;
  }

  .doc-tab.active {
    background: white;
    color: var(--foreground);
    border: 1px solid hsl(var(--border));
    border-bottom-color: white;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    position: relative;
    z-index: 1;
  }

  .doc-tab:hover:not(.active) {
    color: var(--foreground);
  }

  .doc-tab-icon {
    margin-right: 6px;
    width: 14px;
    height: 14px;
  }

  .doc-content {
    background: white;
    height: 100%;
    overflow: hidden;
    border-top: 1px solid hsl(var(--border));
    margin-top: -1px;
  }

  /* 自定义标签下方边框线样式 */
  .tab-border-container {
    position: relative;
  }

  .tab-border-line {
    position: absolute;
    bottom: 0;
    height: 1px;
    background: hsl(var(--border));
  }

  .tab-border-left {
    width: 4rem;
  }

  .tab-border-right {
    width: 100%;
  }

  .dark .doc-tab.active {
    background: hsl(var(--doc-content-bg));
    border-bottom-color: hsl(var(--doc-content-bg));
  }

  .dark .doc-content {
    background: hsl(var(--doc-content-bg));
  }
`;

// 检查两个消息是否属于同一个工具调用
const isSameToolCall = (message1, message2) => {
  // 确保两条消息存在
  if (!message1 || !message2) return false;
  
  // 判断第一条消息是否是思考阶段中的JSON工具调用
  const message1IsThinkingWithJson = message1.messageType === "thinking" && hasToolCallJson(message1.content);
  
  // 判断第二条消息是工具调用相关消息
  const isMessage2ToolRelated = ["tool_call", "tool_execution", "tool_result"].includes(message2.messageType);
  
  // 如果是思考阶段中的JSON工具调用和工具调用消息
  if (message1IsThinkingWithJson && isMessage2ToolRelated) {
    // 提取两者的工具名称
    const toolName1 = extractToolName(message1.content);
    const toolName2 = extractToolName(message2.content);
    
    // 如果工具名称相同，认为是同一个工具调用
    if (toolName1 && toolName2 && toolName1 === toolName2) {
      return true;
    }
  }
  
  // 判断两条消息都是工具相关的消息
  const isMessage1ToolRelated = ["tool_call", "tool_execution", "tool_result"].includes(message1.messageType);
  
  if (!isMessage1ToolRelated || !isMessage2ToolRelated) return false;
  
  // 提取工具名称
  const toolName1 = extractToolName(message1.content);
  const toolName2 = extractToolName(message2.content);
  
  // 如果两个工具名称不为空且相同，很可能是同一个工具调用
  if (toolName1 && toolName2 && toolName1 === toolName2) {
    return true;
  }
  
  // 检查消息类型的状态转换
  const validTransitions = {
    "tool_call": ["tool_execution", "tool_result"],
    "tool_execution": ["tool_result"],
    "tool_result": []
  };
  
  // 如果是有效的状态转换，则视为同一个工具调用
  if (validTransitions[message1.messageType]?.includes(message2.messageType) ||
      validTransitions[message2.messageType]?.includes(message1.messageType)) {
    return true;
  }
  
  return false;
};

export function SplitLayout() {
  // 聊天状态
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isFormSubmitted, setIsFormSubmitted] = useState(false);
  const messageIdCounter = useRef(1);
  
  // 文档状态
  const [planningDoc, setPlanningDoc] = useState({ content: "", title: "规划文档" });
  const [planDoc, setPlanDoc] = useState({ content: "", title: "方案文档" });
  const [currentPlanId, setCurrentPlanId] = useState(null);
  const [currentVersion, setCurrentVersion] = useState(1);
  const [availableVersions, setAvailableVersions] = useState([]);
  
  // 添加状态跟踪文档是否显示和当前激活的tab
  const [showDoc, setShowDoc] = useState(false);
  const [activeTab, setActiveTab] = useState("planning"); // 'planning' 或 'plan'

  // 添加动画状态
  const [isFormVisible, setIsFormVisible] = useState(true);
  const [isChatMounted, setIsChatMounted] = useState(false);

  // 检查是否需要跳过表单
  useEffect(() => {
    // 从后端获取配置
    fetch('/api/config')
      .then(response => response.json())
      .then(config => {
        if (config.skip_form) {
          setIsFormVisible(false);
          setTimeout(() => {
            setIsFormSubmitted(true);
            setIsChatMounted(true);
          }, 0);
        }
      })
      .catch(error => {
        console.error('获取配置失败:', error);
      });
  }, []);

  // 检测文档内容变化以控制显示状态
  useEffect(() => {
    if ((planningDoc.content || planDoc.content) && !showDoc) {
      setTimeout(() => {
        setShowDoc(true);
      }, 300);
    }
  }, [planningDoc.content, planDoc.content]);

  // 当方案文档内容为空时，自动切换到规划文档 tab
  useEffect(() => {
    if (!planDoc.content && activeTab === 'plan') {
      setActiveTab('planning');
    }
  }, [planDoc.content, activeTab]);
  
  // 发送消息处理函数，传递给ChatContainer
  const handleSendMessage = (content) => {
    if (!content.trim()) return;

    // 添加用户消息
    const userMessage = {
      id: messageIdCounter.current,
      content,
      isBot: false,
    };
    
    setMessages(prev => [...prev, userMessage]);
    messageIdCounter.current += 1;
    setIsLoading(true);
    
    // 发送消息
    sendSocketMessage(content);
  };

  // 处理版本切换
  const handleVersionChange = async (version) => {
    if (!currentPlanId) return;
    
    // 发送读取特定版本的消息
    const message = {
      type: "tool_call",
      tool: "方案文档工具",
      action: "read",
      parameters: {
        plan_id: currentPlanId,
        version: parseInt(version, 10)
      }
    };
    
    setIsLoading(true);
    sendSocketMessage(JSON.stringify(message));
  };

  // 处理文档更新
  const handleDocUpdate = (toolName, result, toolData) => {
    const isPlanning = toolName === "规划文档工具";
    const isPlan = toolName === "方案文档工具";
    
    if (!isPlanning && !isPlan) return;
    
    const docContent = result?.content || "";
    const docTitle = result?.title || (isPlanning ? "规划文档" : "方案文档");
    
    // 根据工具名称切换标签页
    setActiveTab(isPlanning ? "planning" : "plan");
    
    // 更新对应的文档内容
    if (isPlanning) {
      setPlanningDoc({ content: docContent, title: docTitle });
    } else {
      setPlanDoc({ content: docContent, title: docTitle });
    }
    
    // 更新版本信息（仅方案文档）
    if (isPlan) {
      if (result?.id) {
        setCurrentPlanId(result.id);
      }
      
      if (result?.version) {
        setCurrentVersion(result.version);
      }
      
      if (result?.new_version) {
        const versions = Array.from(
          { length: result.new_version }, 
          (_, i) => i + 1
        );
        setAvailableVersions(versions);
        setCurrentVersion(result.new_version);
      } else if (result?.version) {
        setAvailableVersions(prev => {
          const maxVersion = Math.max(...prev, result.version);
          return Array.from({ length: maxVersion }, (_, i) => i + 1);
        });
      }
    }
    
    // 显示文档面板
    setShowDoc(true);
  };

  // 初始化WebSocket连接
  useEffect(() => {
    // 处理接收到的消息
    const handleSocketMessage = (message, isChunk = false, isComplete = false) => {
      // 获取消息类型和内容
      const messageType = message.type || "thinking";
      const content = message.content || "";
      
      // 检查是否为工具相关消息
      const isToolRelated = ["tool_call", "tool_execution", "tool_result"].includes(messageType);
      
      // 检查是否是规划文档工具的调用结果
      if (messageType === "tool_result") {
        try {
          const resultMatch = content.match(/```json\s*({[\s\S]*?})\s*```/);
          if (resultMatch && resultMatch[1]) {
            const resultData = JSON.parse(resultMatch[1]);
            const toolData = parseToolCall(content);
            
            if (toolData?.tool === "规划文档工具" || toolData?.tool === "方案文档工具") {
              handleDocUpdate(toolData.tool, resultData.result, toolData);
            }
          }
        } catch (e) {
          console.error("处理文档更新失败:", e);
        }
      }
      
      // 更新消息列表
      setMessages(prev => {
        let updatedMessages;
        
        // 如果是完成状态，标记最后一条消息不再是流式消息
        if (isComplete) {
          updatedMessages = [...prev];
          const lastAIMessage = updatedMessages.findLast(msg => msg.isBot);
          if (lastAIMessage && lastAIMessage.isStreaming) {
            lastAIMessage.isStreaming = false;
          }
          return updatedMessages;
        }
        
        // 如果是工具相关消息，尝试更新现有消息
        if (isToolRelated) {
          // 创建当前消息对象，确保内容是字符串
          const currentMessage = {
            messageType,
            content: content
          };
          
          // 从后往前查找相关的工具消息
          for (let i = prev.length - 1; i >= 0; i--) {
            if (isSameToolCall(prev[i], currentMessage)) {
              updatedMessages = [...prev];
              
              // 如果当前消息是思考阶段且包含JSON，需要分离JSON部分
              if (prev[i].messageType === "thinking" && hasToolCallJson(prev[i].content)) {
                const { beforeJson } = extractJsonPart(prev[i].content);
                
                // 如果前面有思考内容，保留为单独消息
                if (beforeJson && beforeJson.trim()) {
                  updatedMessages[i] = {
                    ...prev[i],
                    content: beforeJson,
                  };
                  
                  // 将工具调用添加为新消息
                  updatedMessages.splice(i + 1, 0, {
                    id: messageIdCounter.current++,
                    messageType: messageType,
                    content: content,
                    isBot: true,
                    isStreaming: !isComplete,
                    isError: false
                  });
                  
                  return updatedMessages;
                }
                
                // 如果没有思考内容，直接将消息替换为工具调用
                updatedMessages[i] = {
                  ...updatedMessages[i],
                  messageType: messageType,
                  content: content,
                  isStreaming: !isComplete
                };
                return updatedMessages;
              }
              
              // 常规更新，确保内容是字符串
              updatedMessages[i] = {
                ...updatedMessages[i],
                messageType: messageType,
                content: content,
                isStreaming: !isComplete
              };
              return updatedMessages;
            }
          }
        }
        
        // 检查流式消息是否可以附加到最后一条消息
        if (isChunk) {
          const lastMessage = prev[prev.length - 1];
          
          if (lastMessage && lastMessage.isBot && lastMessage.isStreaming && 
              lastMessage.messageType === messageType) {
            updatedMessages = [...prev];
            updatedMessages[updatedMessages.length - 1] = {
              ...lastMessage,
              content: lastMessage.content + content
            };
            return updatedMessages;
          }
        }
        
        // 添加新消息
        updatedMessages = [...prev, {
          id: messageIdCounter.current++,
          content: content,
          messageType: messageType,
          isBot: true,
          isStreaming: isChunk && !isComplete,
          isError: messageType === "error"
        }];
        return updatedMessages;
      });
      
      // 如果完成，结束加载状态
      if (isComplete || !isChunk) {
        setIsLoading(false);
      }
    };

    // 处理错误
    const handleSocketError = (error) => {
      setIsLoading(false);
      // 提醒用户连接出错
      setMessages(prev => [...prev, {
        id: messageIdCounter.current,
        content: "与服务器的连接出现问题，请稍后再试。",
        isBot: true,
        isError: true
      }]);
      messageIdCounter.current += 1;
    };

    // 初始化Socket
    initSocket(handleSocketMessage, handleSocketError);

    // 组件卸载时关闭连接
    return () => {
      closeSocket();
    };
  }, []);

  // 处理表单提交
  const handleFormSubmit = (formData, formattedText) => {
    // 先设置表单不可见
    setIsFormVisible(false);
    
    // 等待表单淡出动画完成后显示聊天界面
    setTimeout(() => {
      setIsFormSubmitted(true);
      setIsChatMounted(true);
      
      // 延迟一帧再发送消息，确保界面已经渲染
      requestAnimationFrame(() => {
        // 发送格式化后的文本作为用户的第一条消息
        handleSendMessage(formattedText);
      });
    }, 400);
  };

  return (
    <div className="layout-container">
      <style>{transitionStyle}</style>
      
      {/* 表单层 */}
      {(!isFormSubmitted || isFormVisible) && (
        <div className={`form-container ${!isFormVisible ? 'form-fade-out' : ''}`}>
          <LandingForm onSubmit={handleFormSubmit} />
        </div>
      )}
      
      {/* 聊天界面层 */}
      {isChatMounted && (
        <div className={`flex h-screen overflow-hidden ${isChatMounted ? 'chat-fade-in' : ''}`}>
          {/* 聊天容器 */}
          <div className={`h-full chat-transition ${showDoc ? 'w-3/5 border-r' : 'w-full'} bg-background`}>
            <ChatContainer 
              messages={messages} 
              isLoading={isLoading} 
              onSendMessage={handleSendMessage} 
            />
          </div>
          
          {/* 右侧文档容器 */}
          {showDoc && (
            <div className="w-2/5 h-full flex flex-col slide-in bg-background">
              <div className="flex bg-[hsl(51,26%,99%)] dark:bg-[hsl(var(--doc-header-bg))] relative tab-border-container">
                <div className="flex px-4 pt-4">
                  <button
                    className={`doc-tab ${activeTab === 'planning' ? 'active' : ''}`}
                    onClick={() => setActiveTab('planning')}
                  >
                    <ClipboardList className="h-3.5 w-3.5 doc-tab-icon" />
                    <span>规划文档</span>
                  </button>
                  {planDoc.content && (
                    <button
                      className={`doc-tab ${activeTab === 'plan' ? 'active' : ''}`}
                      onClick={() => setActiveTab('plan')}
                    >
                      <FileText className="h-3.5 w-3.5 doc-tab-icon" />
                      <span>方案文档</span>
                      {activeTab === "plan" && availableVersions.length > 0 && (
                        <div className="ml-1 mr-0">
                          <VersionSelector
                            currentVersion={currentVersion}
                            versions={availableVersions}
                            onVersionChange={handleVersionChange}
                          />
                        </div>
                      )}
                    </button>
                  )}
                </div>

                {/* 标签页下方边框线 */}
                <div className="tab-border-line tab-border-left" style={{ left: '1rem' }}></div>
                <div className="tab-border-line tab-border-right" style={{ right: '0' }}></div>
              </div>

              <div className="flex-1 doc-content">
                <div className={`h-full p-4 ${activeTab === 'planning' ? 'block' : 'hidden'}`}>
                  <DocContainer key="planning-doc" docContent={planningDoc.content} docTitle={planningDoc.title} />
                </div>
                <div className={`h-full p-4 ${activeTab === 'plan' ? 'block' : 'hidden'}`}>
                  <DocContainer key="plan-doc" docContent={planDoc.content} docTitle={planDoc.title} />
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}