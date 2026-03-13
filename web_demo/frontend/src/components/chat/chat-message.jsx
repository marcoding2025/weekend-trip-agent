import React from "react";
import { cn } from "@/lib/utils";
import { ToolCallStatus } from "../ui/tool-call-status";
import { XCircle } from "lucide-react";

// 安全地转义HTML特殊字符
const escapeHtml = (text) => {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
};

// 从消息内容中提取工具名称
export const extractToolName = (content) => {
  if (!content) return "";
  
  // 匹配JSON格式的工具调用
  const jsonRegex = /```(?:json)?\s*(\{[\s\S]*?\})\s*```/;
  const match = content.match(jsonRegex);
  
  if (match && match[1]) {
    try {
      const toolData = JSON.parse(match[1]);
      // 使用统一格式中的 tool 字段
      if (toolData.tool) {
        return toolData.tool;
      }
      // 兼容旧格式
      if (toolData.type === "tool_call" && toolData.parameters) {
        // 特殊处理天气工具调用
        if (toolData.parameters.location && toolData.parameters.date) {
          return "天气预报工具";
        }
        // 特殊处理 POI 点位查询工具调用
        if (toolData.parameters.query && toolData.parameters.region) {
          return "POI查询工具";
        }
        // 特殊处理小红书搜索工具调用
        if (toolData.parameters.keywords) {
          return "小红书搜索工具";
        }
        // 特殊处理上下文访问工具调用
        if (toolData.parameters.action && toolData.parameters.resource_type) {
          return "上下文访问工具";
        }
        // 特殊处理路线规划工具调用
        if (toolData.parameters.origin && toolData.parameters.destination) {
          return "路线规划工具";
        }
        // 特殊处理规划文档工具调用
        if (toolData.parameters.action && 
            (toolData.parameters.content || toolData.parameters.task_number)) {
          return "规划文档工具";
        }
        // 特殊处理方案文档工具调用
        if (toolData.parameters.action && 
            (toolData.parameters.title || toolData.parameters.plan_id || 
             toolData.parameters.content)) {
          return "方案文档工具";
        }
      }
    } catch (e) {
      // JSON解析失败时默认继续
    }
  }
  
  // 尝试匹配其他格式的工具调用，如：【使用工具: 天气预报工具, ...】
  const toolCallRegex = /【使用工具:\s*([^,]+),/;
  const toolCallMatch = content.match(toolCallRegex);
  if (toolCallMatch && toolCallMatch[1]) {
    return toolCallMatch[1].trim();
  }
  
  // 尝试直接从内容中检测常见工具名称
  if (content.includes("天气") && (content.includes("查询") || content.includes("预报"))) {
    return "天气预报工具";
  } else if (content.includes("搜索") && content.includes("小红书")) {
    return "小红书搜索工具";
  } else if (content.includes("规划文档")) {
    return "规划文档工具";
  } else if (content.includes("POI") && content.includes("查询")) {
    return "POI查询工具";
  } else if (content.includes("路线") && content.includes("规划")) {
    return "路线规划工具";
  } else if (content.includes("方案") && content.includes("文档")) {
    return "方案文档工具";
  } else if (content.includes("上下文") && content.includes("访问")) {
    return "上下文访问工具";
  }
  
  // 如果找不到工具名称，默认返回通用名称
  return "工具";
};

// 格式化显示消息内容
const formatMessageContent = (text) => {
  if (!text) return "";
  
  // 先进行HTML转义
  const escapedText = escapeHtml(text);
  
  // 处理工具结果的JSON格式
  const jsonRegex = /```(?:json)?\s*(\{[\s\S]*?\})\s*```/;
  const match = text.match(jsonRegex);
  
  if (match && match[1]) {
    try {
      const toolData = JSON.parse(match[1]);
      // 如果是新的统一格式
      if (toolData.type === "tool_result") {
        // 只显示人类可读的消息部分
        text = text.replace(jsonRegex, "");
      }
    } catch (e) {
      // JSON解析失败时保持原文本
    }
  }

  // 替换函数，保留关键词并添加样式，同时保留换行
  const replaceWithStyled = (text, keyword, colorClass) => {
    const escapedKeyword = keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const pattern = new RegExp(`(${escapedKeyword}[^\n]*(?:\n(?!思考:|行动:|观察:|回应:|结果:)[^\n]*)*)`, 'g');
    return text.replace(pattern, (match) => {
      // 将换行符转换为带样式的<br>标签
      const matchWithLineBreaks = match.replace(/\n{2,}/g, '<div class="double-newline"></div>')
                                      .replace(/\n/g, '<div class="single-newline"></div>');
      
      // 如果是思考部分，移除"思考:"前缀并使用正常颜色
      if (keyword === "思考:") {
        return `<div class="my-1">${matchWithLineBreaks.substring(keyword.length)}</div>`;
      }
      // 其他类型保持原样式
      const styled = matchWithLineBreaks.replace(
        new RegExp(`^${escapedKeyword}`), 
        `<span class="font-semibold ${colorClass}">${keyword}</span>`
      );
      return `<div class="my-1">${styled}</div>`;
    });
  };

  // 突出显示关键词
  let formatted = escapedText;
  formatted = replaceWithStyled(formatted, "行动:", "text-blue-600 dark:text-blue-400");
  formatted = replaceWithStyled(formatted, "观察:", "text-green-600 dark:text-green-400");
  formatted = replaceWithStyled(formatted, "结果:", "text-amber-600 dark:text-amber-400");

  // 对于不在关键词部分的文本，保留换行
  const preserveRemainingLineBreaks = (html) => {
    // 用一个临时标记来保护已经处理过的div内容
    let protectedContent = html.replace(/<div[^>]*>[\s\S]*?<\/div>/g, match => {
      return '###PROTECTED###' + encodeURIComponent(match) + '###PROTECTED###';
    });
    
    // 处理剩余文本中的换行
    protectedContent = protectedContent
      .replace(/\n{2,}/g, '<div class="double-newline"></div>')
      .replace(/\n/g, '<div class="single-newline"></div>');
    
    // 恢复被保护的内容
    return protectedContent.replace(/###PROTECTED###(.*?)###PROTECTED###/g, (_, encoded) => {
      return decodeURIComponent(encoded);
    });
  };

  formatted = preserveRemainingLineBreaks(formatted);

  return formatted;
};

// 检查消息中是否包含JSON工具调用，并判断是否完整
export const hasToolCallJson = (text) => {
  if (!text) return false;
  
  // 检查是否有 JSON 代码块的开始标记
  const hasJsonStart = /```(?:json)?\s*\{/.test(text);
  
  // 如果没有开始标记，直接返回 false
  if (!hasJsonStart) return false;
  
  // 检查是否有完整的 JSON 结构
  const jsonRegex = /```(?:json)?\s*(\{[\s\S]*?\})\s*```/;
  const isComplete = jsonRegex.test(text);
  
  return {
    hasJson: true,
    isComplete
  };
};

// 从消息中提取JSON工具调用部分
export const extractJsonPart = (text) => {
  if (!text) return { beforeJson: "", jsonPart: "", afterJson: "", isComplete: false };
  
  // 首先检查是否有 JSON 开始标记
  const jsonStartRegex = /```(?:json)?\s*\{/;
  const startMatch = text.match(jsonStartRegex);
  
  if (!startMatch) {
    return { beforeJson: text, jsonPart: "", afterJson: "", isComplete: false };
  }
  
  // 检查完整的 JSON 结构
  const jsonRegex = /```(?:json)?\s*(\{[\s\S]*?\})\s*```/;
  const completeMatch = text.match(jsonRegex);
  
  if (completeMatch) {
    // 完整的 JSON 结构
    const jsonStart = text.indexOf(completeMatch[0]);
    const jsonEnd = jsonStart + completeMatch[0].length;
    
    return {
      beforeJson: text.substring(0, jsonStart),
      jsonPart: completeMatch[0],
      afterJson: text.substring(jsonEnd),
      isComplete: true
    };
  } else {
    // 未完成的 JSON 结构
    const jsonStart = text.indexOf(startMatch[0]);
    
    return {
      beforeJson: text.substring(0, jsonStart),
      jsonPart: text.substring(jsonStart),
      afterJson: "",
      isComplete: false
    };
  }
};

// 格式化错误消息
const formatErrorMessage = (message) => {
  if (!message) return "工具调用失败，请稍后重试";

  // 处理工具调用错误
  if (message.includes('工具') && message.includes('失败')) {
    // 提取工具名称
    const toolMatch = message.match(/【(.+?)】/);
    const toolName = toolMatch ? toolMatch[1] : '工具';
    return `${toolName}调用失败，请稍后重试`;
  }

  return message;
};

export function ChatMessage({ 
  message, 
  isBot = false, 
  isError = false,
  isStreaming = false,
  messageType = "thinking",
  prevMessageIsBot = false,
  nextMessageIsBot = false,
  onToolAutoExpand
}) {
  // 添加自定义样式
  const customStyles = `
    .message-content {
      line-height: 1.8;
      font-size: 16px;
    }
    .message-content .single-newline {
      height: 0.15em;
      display: block;
      width: 100%;
    }
    .message-content .double-newline {
      height: 1em;
      display: block;
      width: 100%;
    }
    /* 保证文本容器的稳定性 */
    .stable-text-container {
      padding: 0;
      margin-bottom: 4px;
    }
  `;

  // 处理格式化的消息
  const formattedMessage = isBot ? 
    (isError ? formatErrorMessage(message) : formatMessageContent(message)) 
    : message;
  
  // 判断是否是工具相关的消息类型
  const isToolRelated = ["tool_call", "tool_execution", "tool_result"].includes(messageType) || 
                        (messageType === "error" && message && message.includes("工具"));
  
  // 检查思考阶段消息是否包含JSON工具调用
  const jsonStatus = messageType === "thinking" && !isToolRelated ? hasToolCallJson(message) : { hasJson: false, isComplete: false };
  
  // 提取工具名称，用于工具调用状态组件
  const toolName = extractToolName(message);
  
  // 如果是工具结果，清除全局工具调用记录
  if (messageType === "tool_result") {
    if (!window.shownToolCalls) {
      window.shownToolCalls = {};
    }
    // 只清除当前工具的记录
    if (toolName) {
      delete window.shownToolCalls[toolName];
    }
  }

  // 根据消息类型设置样式
  const getMessageStyle = () => {
    if (isError) return "text-destructive";
    
    switch (messageType) {
      case "thinking":
        return "text-purple-600 dark:text-purple-400";
      case "tool_call":
        return "text-blue-600 dark:text-blue-400";
      case "tool_result":
        return "text-green-600 dark:text-green-400";
      case "tool_execution":
        return "text-blue-500 dark:text-blue-300 italic";
      case "response":
        return "font-medium";
      default:
        return "";
    }
  };

  if (isBot) {
    // 初始化全局工具调用记录
    if (!window.shownToolCalls) {
      window.shownToolCalls = {};
    }
    
    // 检查是否应该在思考阶段显示工具调用
    // 如果这个工具名称之前没有显示过，或者正在思考阶段且有JSON，则显示
    const shouldShowToolCallInThinking = jsonStatus.hasJson && 
      (!window.shownToolCalls[toolName] || messageType === "thinking");
    
    if (shouldShowToolCallInThinking) {
      // 记录当前工具调用，避免重复显示
      window.shownToolCalls[toolName] = true;
      
      const { beforeJson, jsonPart, afterJson, isComplete } = extractJsonPart(message);
      
      return (
        <>
          <style>{customStyles}</style>
          <div className={cn(
            "py-1",
            nextMessageIsBot ? "mb-0.5" : "mb-6"
          )}>
            <div>
              {/* 显示思考部分 */}
              {beforeJson && beforeJson.trim() && (
                <div 
                  className={cn(
                    "text-[16px] text-foreground message-content stable-text-container"
                  )}
                  dangerouslySetInnerHTML={{ __html: formatMessageContent(beforeJson) }}
                />
              )}
              
              {/* 显示JSON工具调用部分 */}
              {jsonPart && (
                <ToolCallStatus 
                  toolName={toolName}
                  messageType="tool_call"
                  content={jsonPart}
                  isComplete={isComplete}
                  onToolAutoExpand={onToolAutoExpand}
                />
              )}
              
              {/* 显示JSON之后的部分 */}
              {afterJson && afterJson.trim() && (
                <div 
                  className={cn(
                    "text-[16px] text-foreground message-content stable-text-container"
                  )}
                  dangerouslySetInnerHTML={{ __html: formatMessageContent(afterJson) }}
                />
              )}
            </div>
          </div>
        </>
      );
    }
    
    return (
      <>
        <style>{customStyles}</style>
        <div className={cn(
          "py-1",
          nextMessageIsBot ? "mb-0.5" : "mb-6"
        )}>
          <div>
            {/* 显示消息类型标签，不是工具相关消息且不是thinking时显示 */}
            {messageType && messageType !== "response" && messageType !== "thinking" && !isToolRelated && (
              <div className="text-xs text-muted-foreground mb-1 capitalize">
                {messageType.replace('_', ' ')}
                {isStreaming && "..."}
              </div>
            )}
            
            {/* 工具调用相关消息使用ToolCallStatus组件展示 */}
            {isToolRelated ? (
              <ToolCallStatus 
                toolName={toolName}
                messageType={messageType}
                content={message}
                onToolAutoExpand={onToolAutoExpand}
              />
            ) : (
              /* 非工具调用消息使用原有的展示方式 */
              <div className="flex items-start gap-2">
                {/* 错误状态显示图标 */}
                {isError && (
                  <XCircle className="h-4 w-4 mt-0.5 flex-shrink-0 text-destructive" />
                )}
                <div 
                  className={cn(
                    "text-[16px] message-content stable-text-container",
                    isError ? "text-destructive" : "text-foreground",
                    messageType === "thinking" ? "" : getMessageStyle()
                  )}
                  dangerouslySetInnerHTML={{ __html: formattedMessage }}
                />
              </div>
            )}
          </div>
        </div>
      </>
    );
  }

  return (
    <div className={cn(
      "py-2",
      "mt-6",
      "mb-6"
    )}>
      <div className="flex justify-end">
        <div className="max-w-[80%] rounded-2xl px-4 py-4 text-[16px] text-black dark:text-white bg-[hsl(40,23%,92%)] dark:bg-[hsl(var(--user-message-bg))]">
          {message}
        </div>
      </div>
    </div>
  );
}