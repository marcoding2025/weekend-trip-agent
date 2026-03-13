import React, { useState, useEffect, useRef, useLayoutEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from 'remark-gfm';
import { ScrollArea } from "@/components/ui/scroll-area";

// 添加光标闪烁的样式
const cursorStyle = {
  animation: 'blink 1s step-end infinite',
  display: 'inline-block',
  verticalAlign: 'middle',
  marginLeft: '2px',
  fontWeight: 'normal',
  color: 'var(--foreground)',
};

// 定义关键帧动画
const keyframesStyle = `
@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

@keyframes fadeIn {
  0% { opacity: 0; }
  100% { opacity: 1; }
}

@keyframes fadeOut {
  0% { opacity: 1; }
  100% { opacity: 0; }
}

/* 文档容器样式 */
.markdown-container {
  width: 100%;
  position: relative;
}

/* 淡入淡出容器 */
.fade-container {
  position: relative;
  width: 100%;
  min-height: 100px; /* 确保容器有最小高度 */
  overflow: hidden; /* 防止内容溢出造成抖动 */
}

.fade-old {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  animation: fadeOut 0.5s ease-out forwards;
  animation-delay: 0.8s; /* 添加0.3秒延迟 */
  z-index: 1;
}

.fade-new {
  position: absolute; /* 改为绝对定位，避免新内容影响布局 */
  top: 0;
  left: 0;
  width: 100%;
  opacity: 0; /* 初始不可见 */
  animation: fadeIn 0.8s ease-in forwards;
  animation-delay: 0s; /* 不延迟，立即开始淡入 */
  z-index: 2;
}

/* 自定义标题样式 */
.doc-content h1 {
  font-size: 1.5rem;
  font-weight: 600;
  margin-top: 0.75rem;
  margin-bottom: 1rem;
  border-bottom: 1px solid var(--border);
  padding-bottom: 0.5rem;
}

.doc-content h2 {
  font-size: 1.25rem;
  font-weight: 600;
  margin-top: 1.25rem;
  margin-bottom: 0.75rem;
}

/* 自定义列表样式 */
.doc-content ul {
  padding-left: 1.5rem;
  margin-top: 0.5rem;
  margin-bottom: 0.75rem;
  list-style: none;
}

.doc-content ul li {
  margin-bottom: 0.5rem;
  position: relative;
  font-size: 16px;
  line-height: 1.5;
}

/* 任务列表样式 */
.doc-content ul li.task-list-item {
  list-style-type: none;
  padding-left: 0;
  margin-left: -1.5rem;
  margin-bottom: 0.5rem;
}

.doc-content ul li.task-list-item::before {
  display: none;
}

.doc-content ul li.task-list-item input[type="checkbox"] {
  margin-right: 0.5rem;
  margin-top: 0.2rem;
  margin-left: 0;
}

/* 非任务列表项的圆点样式 */
.doc-content ul li:not(.task-list-item)::before {
  content: "•";
  position: absolute;
  left: -1rem;
  color: var(--primary);
}

/* 段落样式 */
.doc-content p {
  margin-top: 0.5rem;
  margin-bottom: 0.75rem;
  line-height: 1.5;
  font-size: 16px;
}

/* 强调内容 */
.doc-content strong {
  font-weight: 600;
}

/* 自定义复选框样式 */
.doc-content input[type="checkbox"] {
  appearance: none;
  -webkit-appearance: none;
  width: 1rem;
  height: 1rem;
  border: 1px solid var(--border);
  border-radius: 2px;
  margin-right: 0.5rem;
  position: relative;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  vertical-align: -0.07em;
  background-color: rgb(243 244 246); /* bg-gray-100 */
}

.doc-content input[type="checkbox"]:checked {
  background-color: rgb(34 197 94); /* text-green-500 的色值 */
  border-color: rgb(34 197 94);
}

.doc-content input[type="checkbox"]:checked::after {
  content: '';
  position: absolute;
  left: 6px;
  top: 2px;
  width: 5px;
  height: 10px;
  border: solid white;
  border-width: 0 2px 2px 0;
  transform: rotate(45deg);
}
`;

// 自定义Markdown组件，使用淡入淡出效果
const CustomMarkdown = ({ content, previousContent, isTypingComplete, isUpdate, isFading }) => {
  const fadeContainerRef = useRef(null);
  const oldContentRef = useRef(null);
  const newContentRef = useRef(null);
  
  // 使用useLayoutEffect确保在浏览器绘制前计算布局
  useLayoutEffect(() => {
    if (isFading && fadeContainerRef.current && oldContentRef.current) {
      // 设置容器高度为旧内容高度，避免高度塌陷
      const oldHeight = oldContentRef.current.offsetHeight;
      fadeContainerRef.current.style.minHeight = `${oldHeight}px`;
      
      // 延迟计算新内容高度并调整容器高度
      setTimeout(() => {
        if (newContentRef.current && fadeContainerRef.current) {
          const newHeight = newContentRef.current.offsetHeight;
          fadeContainerRef.current.style.minHeight = `${Math.max(oldHeight, newHeight)}px`;
        }
      }, 350); // 在新内容开始淡入后计算
    }
  }, [isFading, previousContent, content]);
  
  // 如果是淡入淡出转换中
  if (isFading && previousContent) {
    return (
      <div className="fade-container" ref={fadeContainerRef}>
        <div className="fade-old" ref={oldContentRef}>
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {previousContent}
          </ReactMarkdown>
        </div>
        <div className="fade-new" ref={newContentRef}>
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {content}
          </ReactMarkdown>
        </div>
      </div>
    );
  }
  
  // 正常情况，直接显示内容
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]}>
      {content}
    </ReactMarkdown>
  );
};

export function DocContainer({ docContent }) {
  const [displayContent, setDisplayContent] = useState("");
  const [previousContent, setPreviousContent] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [isFading, setIsFading] = useState(false);
  const [isTypingComplete, setIsTypingComplete] = useState(false);
  const [firstDocCreated, setFirstDocCreated] = useState(false);
  const timeoutRef = useRef(null);
  const fadeTimeoutRef = useRef(null);
  const scrollAreaRef = useRef(null);
  const contentRef = useRef(null);
  const scrollPositionRef = useRef(0);
  const typeSpeed = 15;

  // 自动滚动到底部
  useEffect(() => {
    if (isTyping && contentRef.current && scrollAreaRef.current) {
      // 获取内容元素和滚动区域
      const contentElement = contentRef.current;
      const scrollAreaElement = scrollAreaRef.current;
      
      // 滚动到底部
      if (scrollAreaElement.scrollTo) {
        scrollAreaElement.scrollTo({
          top: contentElement.scrollHeight,
          behavior: 'smooth'
        });
      }
    }
  }, [displayContent, isTyping]);

  // 监听docContent变化，处理打字机效果或淡入淡出效果
  useEffect(() => {
    if (docContent === displayContent) return;
    
    // 如果有新内容
    if (docContent) {
      // 判断是首次创建还是更新
      const isUpdate = firstDocCreated;
      
      // 清除之前可能存在的timeout
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
      
      if (fadeTimeoutRef.current) {
        clearTimeout(fadeTimeoutRef.current);
      }
      
      // 如果是更新内容
      if (isUpdate) {
        // 保存滚动位置
        if (scrollAreaRef.current) {
          scrollPositionRef.current = scrollAreaRef.current.scrollTop;
        }
        
        // 启用淡入淡出效果
        setPreviousContent(displayContent);
        setDisplayContent(docContent);
        setIsFading(true);
        setIsTyping(false);
        setIsTypingComplete(true);
        
        // 设置一个定时器，在动画完成后取消淡入淡出状态
        fadeTimeoutRef.current = setTimeout(() => {
          // 先恢复滚动位置
          if (scrollAreaRef.current) {
            scrollAreaRef.current.scrollTop = scrollPositionRef.current;
          }
          
          // 短暂延迟后清除淡入淡出状态，让DOM有时间完成更新
          setTimeout(() => {
            setIsFading(false);
            setPreviousContent("");
          }, 50);
          
        }, 1200); // 增加时间以匹配新的动画延迟
      } else {
        // 首次创建：使用打字机效果
        setIsFading(false);
        setPreviousContent("");
        setIsTyping(true);
        setIsTypingComplete(false);
        let currentIndex = 0;
        
        // 打字机效果函数
        const typeWriter = () => {
          if (currentIndex < docContent.length) {
            setDisplayContent(docContent.substring(0, currentIndex + 1));
            currentIndex++;
            
            // 随机调整打字速度，使其更自然（在8-25ms之间）
            const randomSpeed = Math.floor(Math.random() * 18) + 8;
            timeoutRef.current = setTimeout(typeWriter, randomSpeed);
          } else {
            setIsTyping(false);
            setIsTypingComplete(true);
            setFirstDocCreated(true); // 标记首次文档已创建
          }
        };
        
        // 开始打字
        setDisplayContent("");
        timeoutRef.current = setTimeout(typeWriter, typeSpeed);
      }
    } else {
      // 如果没有内容，重置所有状态
      setDisplayContent("");
      setPreviousContent("");
      setIsTyping(false);
      setIsFading(false);
      setIsTypingComplete(false);
      setFirstDocCreated(false);
    }
    
    // 清理函数
    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
      if (fadeTimeoutRef.current) {
        clearTimeout(fadeTimeoutRef.current);
      }
    };
  }, [docContent, firstDocCreated]);

  return (
    <div className="h-full flex flex-col">
      {/* 添加关键帧动画到DOM */}
      <style>{keyframesStyle}</style>
      <ScrollArea 
        ref={scrollAreaRef}
        className="h-full pr-2"
      >
        {displayContent ? (
          <div 
            ref={contentRef}
            className="prose dark:prose-invert max-w-none doc-content text-base px-4"
          >
            <CustomMarkdown 
              content={displayContent}
              previousContent={previousContent}
              isTypingComplete={isTypingComplete}
              isUpdate={firstDocCreated}
              isFading={isFading}
            />
            {isTyping && <span style={cursorStyle}>|</span>}
          </div>
        ) : (
          <div className="text-muted-foreground text-sm italic px-4">
            暂无规划文档。当活动助手创建规划文档后，内容将显示在这里。
          </div>
        )}
      </ScrollArea>
    </div>
  );
} 