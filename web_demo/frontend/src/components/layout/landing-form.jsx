import React, { useState, useEffect } from "react";
import { Input } from "@/components/ui/input";
import Select, { components } from 'react-select';
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import Cookies from 'js-cookie';

const formStyle = `
  .landing-container {
    position: relative;
    width: 100%;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    padding-top: 7vh;
    transition: all 0.5s ease-in-out;
  }

  .landing-container.submitting {
    padding-top: 2vh;
  }

  .landing-container.submitting::before {
    opacity: 0.3;
    transform: translateX(-50%) scale(0.95);
    filter: blur(3px);
  }

  .landing-container::before {
    content: '';
    position: absolute;
    top: -10%;
    left: 50%;
    transform: translateX(-50%);
    width: 105%;
    height: 105%;
    background-image: url('/file cover - 1.png');
    background-size: contain;
    background-position: center;
    background-repeat: no-repeat;
    z-index: -1;
    transition: all 0.5s ease-in-out;
  }

  .dark .landing-container::before {
    background-image: url('/file cover - 1-dark.png');
  }

  .landing-title {
    font-size: 3rem;
    font-weight: 500;
    letter-spacing: -0.01em;
    margin-bottom: 1rem;
    color: hsl(var(--foreground));
    text-align: center;
    position: relative;
    z-index: 1;
    transition: all 0.5s ease-in-out;
  }

  .landing-title.submitting {
    transform: scale(0.9);
    opacity: 0.7;
  }
  
  .landing-form {
    position: relative;
    width: 600px;
    padding: 2rem;
    background: hsl(var(--background));
    border: 1px solid hsl(var(--border));
    border-radius: 1rem;
    z-index: 1;
    transition: all 0.5s ease-in-out;
  }

  .landing-form.submitting {
    transform: scale(0.98);
  }

  .landing-form .form-row {
    display: flex;
    gap: 1.2rem;
    margin-bottom: 1.5rem;
  }

  .landing-form .form-row:last-child {
    margin-bottom: 0;
  }

  .landing-form .form-field {
    flex: 1;
  }

  .landing-form .field-label {
    display: block;
    font-size: 0.875rem;
    font-weight: 500;
    margin-bottom: 0.5rem;
    color: hsl(var(--foreground));
  }

  /* 自定义 shadcn/UI Input 组件样式 */
  .custom-input {
    width: 100%;
    height: 2.5rem;
    padding: 0.5rem 1rem;
    border: 1px solid hsl(var(--border));
    border-radius: 0.5rem;
    background: hsl(var(--input));
    color: hsl(var(--foreground));
    box-shadow: none !important;
  }

  .dark .custom-input {
    background: hsl(var(--input));
  }

  /* 覆盖 shadcn/UI Input 组件的默认阴影效果 */
  .custom-input:focus-visible {
    box-shadow: none !important;
    outline: 2px solid hsl(var(--ring));
    outline-offset: -1px;
  }

  /* 隐藏数字输入框的加减按钮 */
  .custom-input[type="number"]::-webkit-inner-spin-button,
  .custom-input[type="number"]::-webkit-outer-spin-button {
    -webkit-appearance: none;
    margin: 0;
  }
  
  .custom-input[type="number"] {
    -moz-appearance: textfield;
  }

  /* 自定义多行文本框样式 */
  .custom-textarea {
    width: 100%;
    min-height: 4.5rem;
    max-height: 10.5rem;
    padding: 0.5rem 1rem;
    border: 1px solid hsl(var(--border));
    border-radius: 0.5rem;
    background: hsl(var(--input));
    color: hsl(var(--foreground));
    box-shadow: none !important;
    resize: none;
    line-height: 1.5;
    overflow-y: auto;
    box-sizing: border-box;
  }

  .dark .custom-textarea {
    background: hsl(var(--input));
  }

  .custom-textarea:focus-visible {
    box-shadow: none !important;
    outline: 2px solid hsl(var(--ring));
    outline-offset: -1px;
  }
`;

// 自定义下拉箭头图标
const DropdownIndicator = (props) => {
  return (
    <components.DropdownIndicator {...props}>
      <svg 
        width="12" 
        height="12" 
        viewBox="0 0 24 24" 
        fill="none" 
        stroke="currentColor" 
        strokeWidth="1" 
        strokeLinecap="round" 
        strokeLinejoin="round"
      >
        <polyline points="6 9 12 15 18 9"></polyline>
      </svg>
    </components.DropdownIndicator>
  );
};

// 自定义清除图标
const ClearIndicator = (props) => {
  return (
    <components.ClearIndicator {...props}>
      <svg 
        width="12" 
        height="12" 
        viewBox="0 0 24 24" 
        fill="none" 
        stroke="currentColor" 
        strokeWidth="1" 
        strokeLinecap="round" 
        strokeLinejoin="round"
      >
        <line x1="18" y1="6" x2="6" y2="18"></line>
        <line x1="6" y1="6" x2="18" y2="18"></line>
      </svg>
    </components.ClearIndicator>
  );
};

// 自定义多选值中的删除图标
const MultiValueRemove = (props) => {
  return (
    <components.MultiValueRemove {...props}>
      <svg 
        width="10" 
        height="10" 
        viewBox="0 0 24 24" 
        fill="none" 
        stroke="currentColor" 
        strokeWidth="1" 
        strokeLinecap="round" 
        strokeLinejoin="round"
      >
        <line x1="18" y1="6" x2="6" y2="18"></line>
        <line x1="6" y1="6" x2="18" y2="18"></line>
      </svg>
    </components.MultiValueRemove>
  );
};

function getToday() {
  const today = new Date();
  const yyyy = today.getFullYear();
  const mm = String(today.getMonth() + 1).padStart(2, '0');
  const dd = String(today.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
}

// 活动类型选项
const activityTypeOptions = [
  { value: "outdoor", label: "户外活动" },
  { value: "food", label: "美食" },
  { value: "culture", label: "文化艺术" },
  { value: "sports", label: "运动健身" },
  { value: "tourism", label: "观光游览" },
  { value: "shopping", label: "购物" },
  { value: "entertainment", label: "娱乐" },
  { value: "relax", label: "休闲放松" }
];

// react-select 的自定义样式
const selectStyles = {
  control: (provided) => ({
    ...provided,
    border: '1px solid hsl(var(--border))',
    borderRadius: '0.5rem',
    boxShadow: 'none',
    '&:hover': {
      border: '1px solid hsl(var(--border))',
    },
    padding: '2px',
    minHeight: '2.5rem',
    backgroundColor: 'hsl(var(--input))',
  }),
  menu: (provided) => ({
    ...provided,
    borderRadius: '0.5rem',
    border: '1px solid hsl(var(--border))',
    boxShadow: 'none',
    backgroundColor: 'hsl(var(--input))',
  }),
  option: (provided, state) => ({
    ...provided,
    backgroundColor: state.isSelected 
      ? 'hsl(var(--primary))' 
      : state.isFocused 
      ? 'hsl(var(--muted))' 
      : 'transparent',
    '&:hover': {
      backgroundColor: state.isSelected 
        ? 'hsl(var(--primary))' 
        : 'hsl(var(--muted))',
    },
    color: state.isSelected ? 'hsl(var(--primary-foreground))' : 'hsl(var(--foreground))',
    fontSize: '0.875rem',
    padding: '6px 12px',
  }),
  multiValue: (provided) => ({
    ...provided,
    backgroundColor: 'hsl(var(--muted))',
    borderRadius: '0.25rem',
  }),
  multiValueLabel: (provided) => ({
    ...provided,
    color: 'hsl(var(--foreground))',
    fontSize: '0.75rem',
    padding: '2px 6px',
    opacity: '0.8',
  }),
  multiValueRemove: (provided) => ({
    ...provided,
    color: 'hsl(var(--foreground))',
    '&:hover': {
      backgroundColor: 'hsl(var(--destructive))',
      color: 'hsl(var(--destructive-foreground))',
    },
    padding: '0 4px',
    opacity: '0.6',
  }),
  dropdownIndicator: (provided) => ({
    ...provided,
    color: 'hsl(var(--foreground))',
    padding: '0 8px',
    '&:hover': {
      color: 'hsl(var(--foreground))',
    },
    opacity: '0.6',
  }),
  clearIndicator: (provided) => ({
    ...provided,
    color: 'hsl(var(--foreground))',
    padding: '0 8px',
    '&:hover': {
      color: 'hsl(var(--foreground))',
    },
    opacity: '0.6',
  }),
  indicatorSeparator: (provided) => ({
    ...provided,
    backgroundColor: 'hsl(var(--border))',
    width: '1px',
    marginTop: '4px',
    marginBottom: '4px',
  }),
  input: (provided) => ({
    ...provided,
    margin: '0',
    padding: '0',
    fontSize: '0.875rem',
    color: 'hsl(var(--foreground))',
  }),
  placeholder: (provided) => ({
    ...provided,
    color: 'hsl(var(--muted-foreground))',
    fontSize: '0.875rem',
  }),
  noOptionsMessage: (provided) => ({
    ...provided,
    fontSize: '0.875rem',
    color: 'hsl(var(--muted-foreground))',
    backgroundColor: 'hsl(var(--input))',
  }),
  singleValue: (provided) => ({
    ...provided,
    color: 'hsl(var(--foreground))',
  }),
};

// 加载用户偏好
async function loadUserPreferences() {
  try {
    const response = await fetch('/api/user-preferences');
    if (response.ok) {
      const data = await response.json();
      return data.preferences || [];
    }
  } catch (error) {
    console.error('加载用户偏好失败:', error);
  }
  
  // 如果API请求失败，返回空数组
  return [];
}

// 保存用户偏好
async function saveUserPreferences(preferencesText) {
  try {
    const response = await fetch('/api/user-preferences', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ preferences: preferencesText }),
    });
    
    if (response.ok) {
      return await response.json();
    } else {
      throw new Error(`保存失败: ${response.status}`);
    }
  } catch (error) {
    console.error('保存用户偏好失败:', error);
    return { status: 'error', message: error.message };
  }
}

// 修改 cookie 加载函数
const loadCookieData = () => {
  const cookieFields = ['time', 'location', 'area', 'participants', 'budget'];
  const savedData = {};
  
  for (const field of cookieFields) {
    try {
      const value = Cookies.get(`form_${field}`);
      if (value && value !== 'undefined' && value !== 'null') {
        if (field === 'participants' || field === 'budget') {
          const numValue = Number(value);
          if (!isNaN(numValue)) {
            savedData[field] = value;
          }
        } else {
          const decodedValue = decodeURIComponent(value);
          if (decodedValue.trim()) {
            savedData[field] = decodedValue;
          }
        }
      }
    } catch (e) {
      console.error(`Error loading cookie for ${field}:`, e);
    }
  }
  
  try {
    let activityTypes = Cookies.get('form_activityTypes') || Cookies.get('s');
    if (activityTypes && activityTypes !== 'undefined' && activityTypes !== 'null') {
      const decodedTypes = decodeURIComponent(activityTypes);
      const parsedTypes = JSON.parse(decodedTypes);
      if (Array.isArray(parsedTypes) && parsedTypes.length > 0) {
        savedData.activityTypes = parsedTypes;
      }
    }
  } catch (e) {
    console.error('Error loading activity types from cookie:', e);
  }
  
  return savedData;
};

export function LandingForm({ onSubmit }) {
  const [formData, setFormData] = useState({
    date: getToday(),
    time: '',
    location: '',
    area: '',
    activityTypes: [],
    preferences: '',
    participants: '',
    budget: ''
  });
  
  const [isSaving, setIsSaving] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const textareaRef = React.useRef(null);
  const [cookiesLoaded, setCookiesLoaded] = useState(false);

  // 自动调整文本框高度的函数
  const autoResizeTextarea = () => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      const scrollHeight = textareaRef.current.scrollHeight;
      const minHeight = 4.5 * 16;
      const maxHeight = 10.5 * 16;
      const newHeight = Math.max(minHeight, Math.min(scrollHeight + 4, maxHeight));
      textareaRef.current.style.height = `${newHeight}px`;
    }
  };

  // 当文本内容变化时调整高度
  useEffect(() => {
    autoResizeTextarea();
  }, [formData.preferences]);

  // 从cookies加载历史数据
  useEffect(() => {
    if (!cookiesLoaded) {
      const savedData = loadCookieData();
      if (Object.keys(savedData).length > 0) {
        setFormData(prev => ({
          ...prev,
          ...savedData
        }));
      }
      setCookiesLoaded(true);
    }
  }, [cookiesLoaded]);

  // 专门加载用户偏好
  useEffect(() => {
    const fetchPreferences = async () => {
      try {
        const preferences = await loadUserPreferences();
        const preferencesText = preferences
          .map(pref => pref.preference)
          .join('\n');
        
        if (preferencesText) {
          setFormData(prev => ({
            ...prev,
            preferences: preferencesText
          }));
        }
      } catch (error) {
        console.error('加载用户偏好失败:', error);
      }
    };

    fetchPreferences();
  }, []);

  // 处理输入变化
  const handleInputChange = (field, value) => {
    const newFormData = { ...formData, [field]: value };
    setFormData(newFormData);
    
    // 只有非 preferences 字段才保存到 cookies
    if (field !== 'preferences') {
      const cookieOptions = {
        expires: 7,
        path: '/',
        sameSite: 'Strict',
        secure: window.location.protocol === 'https:'
      };

      if (['time', 'location', 'area'].includes(field)) {
        const cookieValue = encodeURIComponent(value);
        Cookies.set(`form_${field}`, cookieValue, cookieOptions);
      } else if (['participants', 'budget'].includes(field)) {
        Cookies.set(`form_${field}`, value, cookieOptions);
      } else if (field === 'activityTypes') {
        const encodedValue = encodeURIComponent(JSON.stringify(value));
        Cookies.set('form_activityTypes', encodedValue, cookieOptions);
        Cookies.set('s', encodedValue, cookieOptions);
      }
    }
  };

  // 专门处理用户偏好的变化
  const handlePreferencesChange = async (value) => {
    setFormData(prev => ({
      ...prev,
      preferences: value
    }));
    
    // 如果需要立即保存到后端
    if (value.trim()) {
      try {
        await saveUserPreferences(value);
      } catch (error) {
        console.error('保存用户偏好失败:', error);
      }
    }
  };

  // 处理多选变化
  const handleActivityTypesChange = (selectedOptions) => {
    const selectedValues = selectedOptions ? selectedOptions.map(option => option.value) : [];
    handleInputChange('activityTypes', selectedValues);
  };

  // 获取选中的活动类型选项
  const getSelectedActivityTypes = () => {
    return activityTypeOptions.filter(option => 
      formData.activityTypes.includes(option.value)
    );
  };

  // 自定义组件集
  const customComponents = {
    DropdownIndicator,
    ClearIndicator,
    MultiValueRemove
  };

  // 处理表单提交
  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSubmitting(true);
    
    // 将表单数据转换为结构化文本
    const activityTypeLabels = formData.activityTypes.map(type => 
      activityTypeOptions.find(option => option.value === type)?.label
    ).filter(Boolean);

    const formattedText = `我的活动需求是：
- 出行日期：${formData.date}
- 活动时间：${formData.time}
- 出发地点：${formData.location}
- 活动区域：${formData.area}
- 参与人数：${formData.participants}人
- 人均预算：${formData.budget}元/人
- 活动类型：${activityTypeLabels.join('、')}
- 个人偏好：
${formData.preferences.split('\n').map(pref => `  * ${pref}`).join('\n')}
`;

    // 保存用户偏好
    if (formData.preferences) {
      try {
        await saveUserPreferences(formData.preferences);
      } catch (error) {
        console.error('保存用户偏好失败:', error);
      }
    }

    try {
      await onSubmit(formData, formattedText);
    } catch (error) {
      console.error('提交失败:', error);
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <style>{formStyle}</style>
      <div className={`landing-container ${isSubmitting ? 'submitting' : ''}`}>
        <h1 className={`landing-title ${isSubmitting ? 'submitting' : ''}`}>周末上哪逛？</h1>
        <form onSubmit={handleSubmit} className={`landing-form ${isSubmitting ? 'submitting' : ''}`}>
          <div className="form-row">
            <div className="form-field">
              <label className="field-label">出行日期</label>
              <Input 
                type="text" 
                className="custom-input" 
                value={formData.date}
                onChange={(e) => handleInputChange('date', e.target.value)}
              />
            </div>
            <div className="form-field">
              <label className="field-label">活动时间</label>
              <Input 
                type="text" 
                className="custom-input"
                value={formData.time}
                onChange={(e) => handleInputChange('time', e.target.value)}
              />
            </div>
          </div>
          <div className="form-row">
            <div className="form-field">
              <label className="field-label">出发地点</label>
              <Input 
                type="text" 
                className="custom-input"
                value={formData.location}
                onChange={(e) => handleInputChange('location', e.target.value)}
              />
            </div>
            <div className="form-field">
              <label className="field-label">活动区域</label>
              <Input 
                type="text" 
                className="custom-input"
                value={formData.area}
                onChange={(e) => handleInputChange('area', e.target.value)}
              />
            </div>
          </div>
          <div className="form-row">
            <div className="form-field">
              <label className="field-label">参与人数</label>
              <div className="relative">
                <Input 
                  type="number" 
                  className="custom-input pr-12"
                  value={formData.participants}
                  onChange={(e) => handleInputChange('participants', e.target.value)}
                  min="1"
                  placeholder="请输入"
                />
                <span className="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-muted-foreground pointer-events-none">
                  人
                </span>
              </div>
            </div>
            <div className="form-field">
              <label className="field-label">人均预算</label>
              <div className="relative">
                <Input 
                  type="number" 
                  className="custom-input pr-14"
                  value={formData.budget}
                  onChange={(e) => handleInputChange('budget', e.target.value)}
                  min="0"
                  placeholder="请输入"
                />
                <span className="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-muted-foreground pointer-events-none">
                  元/人
                </span>
              </div>
            </div>
          </div>
          <div className="form-row">
            <div className="form-field">
              <label className="field-label">活动类型</label>
              <Select
                isMulti
                options={activityTypeOptions}
                value={getSelectedActivityTypes()}
                onChange={handleActivityTypesChange}
                styles={selectStyles}
                placeholder="选择活动类型"
                classNamePrefix="activity-select"
                closeMenuOnSelect={false}
                hideSelectedOptions={false}
                components={customComponents}
              />
            </div>
          </div>
          <div className="form-row">
            <div className="form-field">
              <label className="field-label">你的偏好</label>
              <Textarea
                className="custom-textarea"
                placeholder="每行输入一个偏好..."
                value={formData.preferences}
                onChange={(e) => handlePreferencesChange(e.target.value)}
                onInput={autoResizeTextarea}
                ref={textareaRef}
              />
            </div>
          </div>
          <div className="form-row mt-4">
            <div className="flex justify-end w-full">
              <Button 
                type="submit" 
                className="bg-primary hover:bg-primary/90 text-primary-foreground" 
                disabled={isSaving}
              >
                {isSaving ? '保存中...' : '开始规划吧'}
              </Button>
            </div>
          </div>
        </form>
      </div>
    </>
  );
} 