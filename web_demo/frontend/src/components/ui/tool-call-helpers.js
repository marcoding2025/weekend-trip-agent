/**
 * 工具调用状态组件辅助函数
 * 包含业务逻辑处理部分，与UI表现分离
 */

// 解析JSON格式的工具调用
export function parseToolCall(content, lastValidToolData, isComplete) {
  // 当没有content时，使用通用工具标识
  if (!content) {
    return lastValidToolData || { tool: "工具" }; 
  }
  
  // 匹配可能的JSON片段，不要求结束符
  const jsonRegex = /```(?:json)?\s*(\{[\s\S]*?)(?:```|$)/;
  const match = content.match(jsonRegex);
  
  if (match && match[1]) {
    try {
      const jsonText = match[1];
      
      // 如果JSON不完整且isComplete为false，尝试提取关键信息
      if (!isComplete) {
        // 尝试提取工具名称和类型等关键字段
        const toolMatch = jsonText.match(/"tool"\s*:\s*"([^"]+)"/);
        const typeMatch = jsonText.match(/"type"\s*:\s*"([^"]+)"/);
        const locationMatch = jsonText.match(/"location"\s*:\s*"([^"]+)"/);
        const keywordsMatch = jsonText.match(/"keywords"\s*:\s*"([^"]+)"/);
        
        if (toolMatch || typeMatch) {
          // 构建部分JSON对象
          const partialData = {
            type: typeMatch ? typeMatch[1] : "tool_call",
            tool: toolMatch ? toolMatch[1] : "工具"
          };
          
          // 添加参数
          if (locationMatch || keywordsMatch) {
            partialData.parameters = {};
            if (locationMatch) partialData.parameters.location = locationMatch[1];
            if (keywordsMatch) partialData.parameters.keywords = keywordsMatch[1];
          }
          
          return partialData;
        }
      }
      
      const jsonData = JSON.parse(jsonText);
      return jsonData;
    } catch (e) {
      return lastValidToolData;
    }
  }
  
  return lastValidToolData;
}

// 获取工具类型相关的所有文本和状态
export function getToolTexts(toolData, messageType) {
  // 1. 获取显示的工具名称
  const displayToolName = getDisplayToolName(toolData);
  
  // 2. 获取参数描述
  const paramsDesc = getParamsDescription(toolData, displayToolName);
  
  // 3. 获取状态
  const status = getStatusFromMessageType(messageType);
  
  // 4. 获取状态文本
  const statusText = getStatusText(status, displayToolName, paramsDesc, toolData);
  
  return { displayToolName, paramsDesc, status, statusText };
}

// 获取实际显示的工具名称
function getDisplayToolName(toolData) {
  // 如果是上下文访问工具，从参数中获取原始工具名称
  if (toolData?.tool === "上下文访问工具" && toolData?.parameters) {
    const { action, resource_type } = toolData.parameters;
    
    // 如果是查询其他工具的执行结果，直接返回resource_type
    if (action === "read_tool_result" && resource_type) {
      return resource_type;
    }
    
    // 其他情况返回"上下文访问工具"
    return toolData.tool;
  }
  
  // 从JSON数据中获取工具名称或使用默认值
  return (toolData?.tool) || "工具";
}

// 获取参数描述
function getParamsDescription(toolData, displayToolName) {
  if (!toolData) return "";
  
  // 获取参数对象
  let params = null;
  
  // 尝试从parameters字段获取参数或从tool_result中获取标题
  if (toolData.parameters) {
    params = toolData.parameters;
  } else if (toolData.type === "tool_result" && toolData.message) {
    // 处理可能的markdown标记，保留标题文本
    const titleText = toolData.message.replace(/^#+\s+/g, '').split('\n')[0].trim();
    params = { title: titleText };
  }
  
  // 如果没有找到参数，返回空字符串
  if (!params) return "";
  
  // 如果有直接标题，优先使用标题
  if (params.title) return params.title;
  
  // 根据工具类型提取不同参数
  let result = "";
  
  switch (displayToolName) {
    case "天气预报工具":
      const location = params.location;
      const date = params.date;
      result = date ? `${location} ${date}` : `${location}`;
      break;
    case "小红书搜索工具":
      result = params.keywords ? `"${params.keywords}"` : "";
      break;
    case "POI查询工具":
      // 处理上下文访问工具查询POI结果的情况
      if (toolData?.tool === "上下文访问工具" && toolData?.parameters?.action === "read_tool_result") {
        const resourceId = params.resource_id;
        if (resourceId) {
          // 从resource_id中提取查询内容
          return resourceId;
        }
        return "";
      }
      
      // 处理原始POI查询的情况
      const query = params.query;
      const region = params.region;
      result = query ? (region ? `"${query}"(${region})` : `"${query}"`) : "";
      break;
    case "路线规划工具":
      const origin = params.origin;
      const destination = params.destination;
      result = (origin && destination) ? `从${origin}到${destination}` : "";
      break;
    case "规划文档工具":
      const planAction = params.action;
      const taskNumber = params.task_number;
      
      if (planAction === "create") result = "新规划";
      else if (planAction === "read" && taskNumber) result = `规划任务${taskNumber}`;
      else if (planAction === "update" && taskNumber) result = `规划任务${taskNumber}的更新`;
      else if (planAction) result = planAction;
      break;
    case "方案文档工具":
      const docAction = params.action;
      const planId = params.plan_id;
      const title = params.title;
      
      if (docAction === "create" && title) result = `"${title}"方案`;
      else if (docAction === "read" && planId) result = `方案${planId}`;
      else if (docAction === "update" && planId) result = `方案${planId}的更新`;
      else if (docAction) result = docAction;
      break;
    case "上下文访问工具":
      const contextAction = params.action;
      const resourceType = params.resource_type;
      const resourceId = params.resource_id;
      
      if (contextAction === "get_template" && resourceType) {
        result = `${resourceType}模板`;
      } else if (contextAction === "read_tool_result" && resourceType && resourceId) {
        result = `${resourceType}结果(ID:${resourceId})`;
      } else if (contextAction === "list_resources") {
        result = "资源列表";
      } else if (resourceType) {
        result = resourceType;
      }
      break;
    default:
      break;
  }
  
  return result;
}

// 根据消息类型映射到状态
function getStatusFromMessageType(messageType) {
  switch (messageType) {
    case "tool_call":
    case "tool_execution":
      return "calling";
    case "tool_result":
      return "completed";
    case "error":
      return "error";
    default:
      return "calling";
  }
}

// 根据状态生成状态文本
function getStatusText(status, displayToolName, paramsDesc, toolData) {
  // 确保displayToolName有值
  const safeDisplayToolName = displayToolName || "工具";
  
  // calling状态的文本生成
  if (status === "calling") {
    const statusPrefix = "正在";
    
    // 通用状态文本（无参数描述时）
    const genericStatusMap = {
      "天气预报工具": `${statusPrefix}查询天气信息...`,
      "小红书搜索工具": `${statusPrefix}搜索信息...`,
      "POI查询工具": `${statusPrefix}查询位置信息...`,
      "路线规划工具": `${statusPrefix}规划路线...`,
      "规划文档工具": `${statusPrefix}处理规划文档...`,
      "方案文档工具": `${statusPrefix}处理方案文档...`,
      "上下文访问工具": `${statusPrefix}访问上下文信息...`
    };
    
    if (!paramsDesc) {
      return genericStatusMap[safeDisplayToolName] || `${statusPrefix}调用工具...`;
    }
    
    // 有参数描述时的状态文本
    switch (safeDisplayToolName) {
      case "天气预报工具":
        return `${statusPrefix}查询${paramsDesc}的天气...`;
      case "小红书搜索工具":
        return `${statusPrefix}小红书搜索${paramsDesc}...`;
      case "POI查询工具":
        // 去除【X】前缀
        const cleanParamsDesc = paramsDesc.replace(/^【.*?】\s*/, '');
        return `${statusPrefix}查询${cleanParamsDesc}的位置信息...`;
      case "路线规划工具":
        return `${statusPrefix}规划${paramsDesc}的路线...`;
      case "规划文档工具":
        const planAction = toolData?.parameters?.action;
        if (planAction === "create") return `${statusPrefix}创建${paramsDesc}...`;
        if (planAction === "read") return `${statusPrefix}读取${paramsDesc}...`;
        if (planAction === "update") return `${statusPrefix}更新${paramsDesc}...`;
        return `${statusPrefix}处理${paramsDesc}...`;
      case "方案文档工具":
        const docAction = toolData?.parameters?.action;
        if (docAction === "create") return `${statusPrefix}创建${paramsDesc}...`;
        if (docAction === "read") return `${statusPrefix}读取${paramsDesc}...`;
        if (docAction === "update") return `${statusPrefix}更新${paramsDesc}...`;
        return `${statusPrefix}处理${paramsDesc}...`;
      case "上下文访问工具":
        const contextAction = toolData?.parameters?.action;
        if (contextAction === "get_template") return `${statusPrefix}获取${paramsDesc}...`;
        if (contextAction === "read_tool_result") return `${statusPrefix}读取${paramsDesc}...`;
        if (contextAction === "list_resources") return `${statusPrefix}列出${paramsDesc}...`;
        return `${statusPrefix}访问${paramsDesc}...`;
      default:
        return `${statusPrefix}处理${paramsDesc}...`;
    }
  } else if (status === "completed") {
    switch (safeDisplayToolName) {
      case "天气预报工具":
        return paramsDesc ? `${paramsDesc}的天气查询完成` : `${safeDisplayToolName}查询完成`;
      case "小红书搜索工具":
        return paramsDesc || `${safeDisplayToolName}查询完成`;
      case "POI查询工具":
        if (paramsDesc) {
          // 去除【X】前缀
          const cleanParamsDesc = paramsDesc.replace(/^【.*?】\s*/, '');
          // 如果是工具结果，尝试从message中提取更多信息
          if (toolData?.type === "tool_result" && toolData?.message) {
            return `${cleanParamsDesc}的位置信息查询完成`;
          }
          return `${cleanParamsDesc}的位置信息查询完成`;
        }
        // 直接返回工具名称的查询完成
        return `${safeDisplayToolName}查询完成`;
      case "路线规划工具":
        if (paramsDesc) {
          // 从content中提取更精准的路线信息
          if (toolData?.type === "tool_result" && toolData?.message) {
            const routeMatch = toolData.message.match(/【驾车路线】\n(.*)\n/);
            if (routeMatch && routeMatch[1]) {
              return `${routeMatch[1]} 的路线规划完成`;
            }
          }
          return `${paramsDesc}的路线规划完成`;
        }
        return `${safeDisplayToolName}查询完成`;
      case "规划文档工具":
      case "方案文档工具":
      case "上下文访问工具":
        // 判断是否是上下文访问工具查看输出模板的情况
        if (safeDisplayToolName === "上下文访问工具") {
          // 检查工具调用结果的内容中是否包含方案输出模板相关内容
          const resultStr = JSON.stringify(toolData);
          if (resultStr.includes("output_format") || 
              resultStr.includes("方案输出模板") || 
              (toolData?.message && toolData.message.includes("方案输出模板"))) {
            return `已获取到方案输出模板`;
          }
        }
        return paramsDesc || `${safeDisplayToolName}查询完成`;
      default:
        return `${safeDisplayToolName}查询完成`;
    }
  } else if (status === "error") {
    return `${safeDisplayToolName}调用失败`;
  }
  return "";
} 