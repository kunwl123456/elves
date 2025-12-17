"""LLM服务封装"""
from openai import OpenAI, AzureOpenAI
from loguru import logger
from typing import List, Dict, Optional
from config import settings
import os


class LLMService:
    """大语言模型服务"""
    
    def __init__(self):
        """初始化LLM客户端"""
        self.provider = settings.LLM_PROVIDER.lower()
        
        if self.provider == "azure_openai":
            self._init_azure_openai()
        else:
            self._init_openai()
    
    def _init_openai(self):
        """初始化OpenAI客户端"""
        self.client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL
        )
        self.model = settings.OPENAI_MODEL
        logger.info(f"使用 OpenAI 模型: {self.model}")
    
    def _init_azure_openai(self):
        """初始化Azure OpenAI客户端"""
        self.client = AzureOpenAI(
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            timeout=60.0,  # 设置 60 秒超时
            max_retries=3  # 最多重试 3 次
        )
        self.model = settings.AZURE_OPENAI_DEPLOYMENT
        logger.info(f"使用 Azure OpenAI 部署: {self.model}")
    
    def chat(self, messages: List[Dict[str, str]], 
             temperature: float = 0.7, 
             max_tokens: int = 2000) -> Optional[str]:
        """聊天对话"""
        try:
            return self._chat_openai(messages, temperature, max_tokens)
        except Exception as e:
            logger.exception(f"LLM调用异常: {e}")
            return None
    
    def _chat_openai(self, messages: List[Dict[str, str]], 
                     temperature: float, max_tokens: int) -> Optional[str]:
        """OpenAI/Azure OpenAI 聊天"""
        logger.debug(f"发送聊天请求到模型: {self.model}")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        logger.debug(f"收到响应，tokens: {response.usage.total_tokens if hasattr(response, 'usage') else 'N/A'}")
        return response.choices[0].message.content
    
    def chat_with_context(self, query: str, context: str, 
                          system_prompt: Optional[str] = None) -> Optional[str]:
        """带上下文的对话"""
        if system_prompt is None:
            system_prompt = """你是一个专业的投资管理助手，负责帮助用户分析数据、整理文档、生成报告。
请基于提供的上下文信息，准确、专业地回答用户的问题。
如果上下文中没有相关信息，请明确说明。"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"上下文信息：\n{context}\n\n用户问题：\n{query}"}
        ]
        
        return self.chat(messages)
    
    def extract_structured_data(self, text: str, schema: Dict) -> Optional[Dict]:
        """从文本中提取结构化数据"""
        prompt = f"""请从以下文本中提取信息，按照指定的结构返回JSON格式数据。

数据结构：
{schema}

文本内容：
{text}

请严格按照JSON格式返回，不要包含任何其他说明文字。"""
        
        messages = [
            {"role": "system", "content": "你是一个数据提取专家，擅长从文本中提取结构化信息。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = self.chat(messages, temperature=0.1)
            if not response:
                return None
            
            # 解析JSON
            import json
            # 去除可能的markdown代码块标记
            response = response.strip()
            if response.startswith("```json"):
                response = response[7:]
            if response.startswith("```"):
                response = response[3:]
            if response.endswith("```"):
                response = response[:-3]
            
            return json.loads(response.strip())
            
        except Exception as e:
            logger.exception(f"提取结构化数据异常: {e}")
            return None
    
    def summarize(self, text: str, max_length: int = 500) -> Optional[str]:
        """文本摘要"""
        prompt = f"""请对以下文本进行摘要，提取核心要点。摘要长度不超过{max_length}字。

文本内容：
{text}"""
        
        messages = [
            {"role": "system", "content": "你是一个专业的文本摘要专家。"},
            {"role": "user", "content": prompt}
        ]
        
        return self.chat(messages, temperature=0.3)
    
    def classify_intent(self, query: str) -> str:
        """意图识别"""
        prompt = f"""请判断用户查询的意图类型，从以下类别中选择一个：

1. data_query - 数据查询（查询、列出、统计某些数据）
2. document_analysis - 文档分析（提取、分析文档内容）
3. report_generation - 报告生成（生成、制作报告或材料）
4. information_search - 信息检索（搜索、查找信息）
5. meeting_summary - 会议总结（整理会议记录）
6. general_chat - 一般对话（问候、闲聊等）

用户查询：{query}

请只返回类别代码，不要包含任何解释。"""
        
        messages = [
            {"role": "system", "content": "你是一个意图识别专家。"},
            {"role": "user", "content": prompt}
        ]
        
        response = self.chat(messages, temperature=0.1, max_tokens=50)
        if not response:
            return "general_chat"
        
        # 提取意图类别
        intent = response.strip().lower()
        valid_intents = [
            "data_query", "document_analysis", "report_generation",
            "information_search", "meeting_summary", "general_chat"
        ]
        
        for valid_intent in valid_intents:
            if valid_intent in intent:
                return valid_intent
        
        return "general_chat"
    
    def generate_report_section(self, section_name: str, data: Dict, 
                               template: Optional[str] = None) -> Optional[str]:
        """生成报告章节内容"""
        if template:
            prompt = f"""请根据以下数据和模板，生成报告的"{section_name}"章节内容。

数据：
{data}

模板：
{template}

请生成专业、简洁的报告内容。"""
        else:
            prompt = f"""请根据以下数据，生成报告的"{section_name}"章节内容。

数据：
{data}

请生成专业、简洁的报告内容，包括数据分析、关键洞察和建议。"""
        
        messages = [
            {"role": "system", "content": "你是一个专业的投资分析报告撰写专家。"},
            {"role": "user", "content": prompt}
        ]
        
        return self.chat(messages, temperature=0.5, max_tokens=1500)
    
    def analyze_data_trend(self, data: List[Dict], metric: str) -> Optional[str]:
        """分析数据趋势"""
        prompt = f"""请分析以下数据的"{metric}"指标趋势，提供专业的分析意见。

数据：
{data}

请从以下角度分析：
1. 整体趋势（增长/下降/稳定）
2. 关键变化点
3. 可能的原因
4. 风险提示
5. 建议"""
        
        messages = [
            {"role": "system", "content": "你是一个专业的数据分析师，擅长财务和业务数据分析。"},
            {"role": "user", "content": prompt}
        ]
        
        return self.chat(messages, temperature=0.4, max_tokens=1000)
    
    def extract_meeting_minutes(self, transcript: str) -> Optional[Dict]:
        """提取会议纪要"""
        schema = {
            "会议主题": "string",
            "核心结论": ["string"],
            "主要观点": [
                {
                    "发言人": "string",
                    "观点": "string"
                }
            ],
            "待办事项": [
                {
                    "任务": "string",
                    "负责人": "string",
                    "截止时间": "string"
                }
            ],
            "关键决策": ["string"],
            "下一步行动": ["string"]
        }
        
        return self.extract_structured_data(transcript, schema)
    
    def get_embedding(self, text: str) -> Optional[List[float]]:
        """获取文本嵌入向量"""
        try:
            # 优先使用本地模型（不需要API Key）
            embedding_model = getattr(settings, 'EMBEDDING_MODEL', 'text-embedding-ada-002')
            
            # 如果配置的是本地模型，使用 sentence-transformers
            if 'sentence-transformers' in embedding_model or embedding_model.startswith('all-'):
                return self._get_embedding_local(text)
            # 否则根据 LLM provider 选择在线 API
            elif self.provider == "azure_openai":
                return self._get_embedding_azure_openai(text)
            else:
                return self._get_embedding_openai(text)
        except Exception as e:
            logger.exception(f"获取嵌入向量异常: {e}")
            return None
    
    def _get_embedding_local(self, text: str) -> Optional[List[float]]:
        """本地嵌入向量（sentence-transformers）"""
        try:
            from sentence_transformers import SentenceTransformer
            
            # 懒加载本地模型（只初始化一次）
            if not hasattr(self, '_local_embedding_model'):
                model_name = getattr(settings, 'EMBEDDING_MODEL', 'all-MiniLM-L6-v2')
                logger.info(f"加载本地 embedding 模型: {model_name}")
                self._local_embedding_model = SentenceTransformer(model_name)
            
            # 生成向量
            embedding = self._local_embedding_model.encode(text, convert_to_numpy=True)
            return embedding.tolist()
        except Exception as e:
            logger.exception(f"本地模型生成向量失败: {e}")
            return None
    
    def _get_embedding_openai(self, text: str) -> Optional[List[float]]:
        """OpenAI嵌入向量"""
        response = self.client.embeddings.create(
            model=settings.EMBEDDING_MODEL,
            input=text
        )
        return response.data[0].embedding
    
    def _get_embedding_azure_openai(self, text: str) -> Optional[List[float]]:
        """Azure OpenAI嵌入向量"""
        try:
            # 优先使用专门的 embedding 部署,如果没有配置则使用主部署
            deployment = settings.AZURE_OPENAI_EMBEDDING_DEPLOYMENT or settings.AZURE_OPENAI_DEPLOYMENT
            
            if not deployment:
                logger.error("Azure OpenAI embedding deployment 未配置")
                return None
            
            logger.debug(f"使用 Azure OpenAI embedding 部署: {deployment}")
            
            response = self.client.embeddings.create(
                model=deployment,
                input=text
            )
            
            embedding = response.data[0].embedding
            logger.debug(f"成功获取 embedding 向量,维度: {len(embedding)}")
            
            return embedding
            
        except Exception as e:
            logger.exception(f"Azure OpenAI embedding 调用失败: {e}")
            return None


# 全局LLM服务实例
llm_service = LLMService()

