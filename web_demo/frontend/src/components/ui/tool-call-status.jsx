import React, { useState, useEffect, useRef, useLayoutEffect } from "react";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "./collapsible";
import { cn } from "@/lib/utils";
import { parseToolCall, getToolTexts } from "./tool-call-helpers";

// 工具 logo 映射
const TOOL_LOGOS = {
  "小红书搜索工具": "/XiaohongshuLOGO.png",
  "POI查询工具": "/baidumapsLOGO.png",
  "路线规划工具": "/baidumapsLOGO.png",
  "天气预报工具": "/Weatherlogo.png"
};

/**
 * 工具调用状态组件
 * 纯展示组件，用于显示工具调用状态
 * 直接与消息类型系统集成，支持JSON格式工具调用
 */
export function ToolCallStatus({ 
  messageType = "tool_call", // tool_call, tool_execution, tool_result, error
  content = "",
  isComplete = true,
  onClose,
  onToolAutoExpand  // 新增这个属性
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [isManualToggle, setIsManualToggle] = useState(false);
  // 保存最后一次成功解析的工具数据，解决状态切换时参数丢失问题
  const lastValidToolDataRef = useRef(null);
  
  // 使用辅助函数解析工具数据
  const toolData = parseToolCall(content, lastValidToolDataRef.current, isComplete);
  if (toolData && toolData !== lastValidToolDataRef.current) {
    lastValidToolDataRef.current = toolData;
  }
  
  // 使用辅助函数获取显示文本和状态
  const { displayToolName, status, statusText } = getToolTexts(toolData, messageType);
  
  // 根据工具类型和状态自动控制展开收起
  useEffect(() => {
    // 如果是手动触发的展开/收起，不要覆盖状态
    if (isManualToggle) {
      return;
    }

    // 需要默认展开的工具列表
    const autoExpandTools = [
      "小红书搜索工具", 
      "POI查询工具", 
      "路线规划工具", 
      "天气预报工具"
    ];
    
    // 判断当前工具是否应该自动展开
    const shouldAutoExpand = 
      // 工具调用完成且在自动展开工具列表中
      (status === "completed" && autoExpandTools.includes(displayToolName)) ||
      // 或者是错误状态（所有工具的错误都应该展示）
      (status === "error");
    
    // 只有在状态变化为完成或出错时才自动设置展开状态
    if (shouldAutoExpand) {
      setIsOpen(true);
    } else if (status === "completed" && !autoExpandTools.includes(displayToolName)) {
      // 确保不在自动展开列表中的工具在完成后保持收起状态
      setIsOpen(false);
    }
  }, [status, displayToolName, isManualToggle]);

  // 监听内容展开状态，确保内容完全渲染后再触发回调
  useLayoutEffect(() => {
    if (isOpen && onToolAutoExpand) {
      // 使用 requestAnimationFrame 等待下一帧
      requestAnimationFrame(() => {
        onToolAutoExpand();
      });
    }
  }, [isOpen, onToolAutoExpand]);

  // 处理手动展开/收起
  const handleOpenChange = (open) => {
    setIsManualToggle(true);
    setIsOpen(open);
    // 手动展开时不触发滚动
  };

  return (
    <div className="max-w-3xl mx-auto mb-3">
      <style jsx global>{`
        /* 移除所有滚动条样式 */
        ::-webkit-scrollbar {
          display: none;
        }
        
        * {
          -ms-overflow-style: none;  /* IE and Edge */
          scrollbar-width: none;  /* Firefox */
        }

        /* 扫光动画效果 */
        @keyframes shine {
          0% {
            background-position: 150% 25%;   /* 动画起始位置，与 background-size 第一个值对应 */
          }
          100% {
            background-position: -70% 70%;   /* 动画结束位置，控制扫光移动距离 */
          }
        }

        .calling-text-shine {
          /* 渐变背景设置 */
          background: linear-gradient(
            90deg,
            var(--text-color) 0%,
            var(--text-color) 20%,    /* 扫光开始位置，减小数值会增加扫光宽度 */
            var(--shine-color) 50%,    /* 扫光中心位置 */
            var(--text-color) 50%,    /* 扫光结束位置，增加数值会增加扫光宽度 */
            var(--text-color) 100%
          );
          background-size: 170% 150%;  /* 背景尺寸，影响扫光移动范围 */
          -webkit-background-clip: text;
          background-clip: text;
          color: transparent;
          animation: shine 1s linear infinite;  /* 动画时长和方式 */
          --text-color: hsl(var(--foreground) / 0.5);  /* 文字颜色和透明度 */
          --shine-color: hsl(var(--foreground));      /* 扫光颜色，完全不透明 */
        }

        .dark .calling-text-shine {
          --text-color: hsl(var(--foreground) / 0.5);
          --shine-color: hsl(var(--foreground));
        }
      `}</style>
      <Collapsible
        open={isOpen}
        onOpenChange={handleOpenChange}
        className={cn(
          "rounded-md border border-[hsl(var(--border))] dark:border-[hsl(var(--border))] bg-transparent text-card-foreground transition-all duration-200",
          !isComplete && "opacity-90",
          isOpen && "bg-white dark:bg-[hsl(var(--tool-bg))]",
          "hover:bg-white/50 hover:dark:bg-[hsl(var(--tool-bg-hover))]"
        )}
      >
        <CollapsibleTrigger asChild>
          <div className="flex items-center justify-between px-4 py-2 min-h-[40px] cursor-pointer">
            <div className="flex items-center gap-2 flex-grow">
              {status === "calling" ? (
                TOOL_LOGOS[displayToolName] ? (
                  <img 
                    src={TOOL_LOGOS[displayToolName]} 
                    alt={displayToolName}
                    className="h-4 w-4 flex-shrink-0 object-contain"
                  />
                ) : (
                  <div className="animate-spin h-3.5 w-3.5 flex-shrink-0 border border-[hsl(var(--foreground)/0.5)] border-t-transparent rounded-full" />
                )
              ) : status === "completed" ? (
                TOOL_LOGOS[displayToolName] ? (
                  <img 
                    src={TOOL_LOGOS[displayToolName]} 
                    alt={displayToolName}
                    className="h-4 w-4 flex-shrink-0 object-contain opacity-100"
                  />
                ) : (
                  <CheckIcon className="h-4 w-4 flex-shrink-0 text-green-500" />
                )
              ) : (
                <XIcon className="h-4 w-4 flex-shrink-0 text-red-500" />
              )}
              
              <span className={cn(
                "text-sm font-semibold leading-none",
                status === "completed" && "text-green-600 dark:text-green-400",
                status === "error" && "text-red-600 dark:text-red-400",
                status === "calling" && "calling-text-shine"
              )}>
                {statusText}
              </span>
            </div>
            
            {content && (
              <div className="w-8 h-8 flex items-center justify-center">
                <ChevronDownIcon
                  className={cn(
                    "h-4 w-4 transition-transform duration-200 text-foreground/60",
                    isOpen ? "transform rotate-180" : ""
                  )}
                />
              </div>
            )}
          </div>
        </CollapsibleTrigger>
        
        {content && (
          <CollapsibleContent className="px-4 pb-0">
            <div className="max-h-[200px] overflow-y-auto">
              {(() => {
                // 新的统一格式显示
                if (toolData && toolData.type === "tool_result") {
                  return (
                    <>
                      {toolData.message && (
                      <div className="text-sm text-muted-foreground whitespace-pre-wrap break-words mb-2">
                        {toolData.message}
                      </div>
                      )}
                      <div className="bg-[hsl(40,38%,97%)] dark:bg-[hsl(var(--code-block-bg))] rounded-md px-3 py-2">
                        <pre className="text-sm text-muted-foreground whitespace-pre-wrap break-words">
                          <code className="language-json">
                            {JSON.stringify(toolData, null, 2)}
                          </code>
                        </pre>
                      </div>
                    </>
                  );
                }
                
                // 分离 JSON 部分和非 JSON 部分
                const parts = content.split(/(?=```json)|(?<=```\s*$)/);
                
                return parts.map((part, index) => {
                  if (part.trim().includes('```json')) {
                    return (
                      <div key={index} className="bg-[hsl(40,38%,97%)] dark:bg-[hsl(var(--code-block-bg))] rounded-md px-3 py-2 my-2">
                        <pre className="text-sm text-muted-foreground whitespace-pre-wrap break-words">
                          <code className="language-json">
                            {part}
                          </code>
                        </pre>
                      </div>
                    );
                  } else {
                    return (
                      <div key={index} className="text-sm text-muted-foreground whitespace-pre-wrap break-words my-2">
                        {part}
                      </div>
                    );
                  }
                });
              })()}
            </div>
          </CollapsibleContent>
        )}
      </Collapsible>
    </div>
  );
}

// 导入图标组件
function CheckIcon(props) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      {...props}
    >
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );
}

function XIcon(props) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      {...props}
    >
      <line x1="18" y1="6" x2="6" y2="18" />
      <line x1="6" y1="6" x2="18" y2="18" />
    </svg>
  );
}

function ChevronDownIcon(props) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      {...props}
    >
      <polyline points="6 9 12 15 18 9" />
    </svg>
  );
} 