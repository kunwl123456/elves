"""RAG (检索增强生成) 引擎"""
from loguru import logger
from typing import Dict, List, Optional
from core.vector_store import vector_store
from core.llm_service import llm_service
from core.feishu_client import feishu_client


class RAGEngine:
    """RAG引擎，实现检索增强生成"""
    
    def __init__(self):
        """初始化RAG引擎"""
        self.vector_store = vector_store
        self.llm = llm_service
        self.feishu = feishu_client
    
    def query(self, question: str, user_permissions: Dict, 
              n_results: int = 5) -> Dict:
        """
        执行RAG查询
        
        Args:
            question: 用户问题
            user_permissions: 用户权限信息
            n_results: 检索结果数量
        
        Returns:
            包含答案和来源的字典
        """
        try:
            # 1. 识别意图
            intent = self.llm.classify_intent(question)
            logger.info(f"识别到意图: {intent}")
            
            # 2. 根据意图路由到不同的处理流程
            if intent == "data_query":
                return self._handle_data_query(question, user_permissions)
            elif intent == "document_analysis":
                return self._handle_document_analysis(question, user_permissions, n_results)
            elif intent == "information_search":
                return self._handle_information_search(question, user_permissions, n_results)
            else:
                return self._handle_general_query(question, user_permissions, n_results)
        
        except Exception as e:
            logger.exception(f"RAG查询异常: {e}")
            return {
                "answer": "抱歉，处理您的问题时出现了错误，请稍后重试。",
                "sources": [],
                "error": str(e)
            }
    
    def _handle_data_query(self, question: str, user_permissions: Dict) -> Dict:
        """处理数据查询"""
        logger.info("处理数据查询")
        
        # 这里需要解析查询意图，确定要查询哪个表格
        # 简化示例：假设用户提供了表格标识
        
        # 检索相关的表格记录
        filters = {"source_type": "bitable"}
        docs = self.vector_store.search(question, n_results=10, filters=filters)
        
        if not docs:
            return {
                "answer": "抱歉，没有找到相关的数据。",
                "sources": []
            }
        
        # 整理检索到的数据
        data_context = "\n\n".join([
            f"记录 {i+1}:\n{doc['content']}" 
            for i, doc in enumerate(docs)
        ])
        
        # 使用LLM分析数据
        answer = self.llm.chat_with_context(
            query=question,
            context=data_context,
            system_prompt="你是一个数据分析助手。请基于提供的表格数据，回答用户的问题。如果需要计算，请进行准确的计算。"
        )
        
        return {
            "answer": answer or "无法生成答案",
            "sources": [doc["metadata"] for doc in docs]
        }
    
    def _handle_document_analysis(self, question: str, user_permissions: Dict, 
                                  n_results: int) -> Dict:
        """处理文档分析"""
        logger.info("处理文档分析")
        
        # 检索相关文档
        filters = {"source_type": "document"}
        docs = self.vector_store.search(question, n_results=n_results, filters=filters)
        
        if not docs:
            return {
                "answer": "抱歉，没有找到相关的文档。",
                "sources": []
            }
        
        # 整理文档内容
        doc_context = "\n\n---\n\n".join([
            f"文档片段 {i+1} (来源: {doc['metadata'].get('title', '未知')}):\n{doc['content']}"
            for i, doc in enumerate(docs)
        ])
        
        # 使用LLM分析文档
        answer = self.llm.chat_with_context(
            query=question,
            context=doc_context,
            system_prompt="你是一个文档分析助手。请基于提供的文档内容，提取和分析用户需要的信息。请引用具体的文档来源。"
        )
        
        return {
            "answer": answer or "无法生成答案",
            "sources": [doc["metadata"] for doc in docs],
            "retrieved_docs": len(docs)
        }
    
    def _handle_information_search(self, question: str, user_permissions: Dict, 
                                   n_results: int) -> Dict:
        """处理信息检索"""
        logger.info("处理信息检索")
        
        # 全局检索
        docs = self.vector_store.search(question, n_results=n_results)
        
        if not docs:
            return {
                "answer": "抱歉，没有找到相关的信息。",
                "sources": []
            }
        
        # 整理检索结果
        search_results = []
        for i, doc in enumerate(docs):
            metadata = doc["metadata"]
            search_results.append({
                "index": i + 1,
                "content": doc["content"][:200] + "...",  # 摘要
                "source": metadata.get("title") or metadata.get("source_type", "未知来源"),
                "relevance": 1 - doc["distance"] if doc["distance"] else 0
            })
        
        # 生成摘要答案
        context = "\n\n".join([
            f"{r['index']}. {r['source']}\n{r['content']}"
            for r in search_results
        ])
        
        answer = self.llm.chat_with_context(
            query=question,
            context=context,
            system_prompt="你是一个信息检索助手。请基于检索到的信息，为用户提供准确的答案，并注明信息来源。"
        )
        
        return {
            "answer": answer or "无法生成答案",
            "sources": search_results,
            "retrieved_docs": len(docs)
        }
    
    def _handle_general_query(self, question: str, user_permissions: Dict, 
                             n_results: int) -> Dict:
        """处理通用查询"""
        logger.info("处理通用查询")
        
        # 检索相关内容
        docs = self.vector_store.search(question, n_results=n_results)
        
        if not docs:
            # 没有相关文档，直接使用LLM回答
            answer = self.llm.chat([
                {"role": "system", "content": "你是一个友好、专业的助手。"},
                {"role": "user", "content": question}
            ])
            
            return {
                "answer": answer or "抱歉，我无法回答这个问题。",
                "sources": []
            }
        
        # 有相关文档，使用RAG
        context = "\n\n".join([doc["content"] for doc in docs])
        answer = self.llm.chat_with_context(question, context)
        
        return {
            "answer": answer or "无法生成答案",
            "sources": [doc["metadata"] for doc in docs],
            "retrieved_docs": len(docs)
        }
    
    def sync_feishu_document(self, document_id: str, user_info: Dict) -> bool:
        """同步飞书文档到向量库"""
        try:
            logger.info(f"🔄 开始同步文档到向量库: document_id={document_id}, user={user_info.get('user_id')}")
            
            # 获取文档内容（包含标题）
            doc_data = self.feishu.get_document_content(document_id)
            if not doc_data:
                logger.error(f"获取文档内容失败: {document_id}")
                return False
            
            title = doc_data.get("title", "未命名文档")
            content = doc_data.get("content", "")
            
            if not content:
                logger.error(f"文档内容为空: {document_id}")
                return False
            
            # 添加到向量库
            metadata = {
                "source_type": "document",
                "document_id": document_id,
                "title": title,  # 添加标题
                "sync_by": user_info.get("user_id", "unknown"),
                "sync_time": str(__import__("datetime").datetime.now())
            }
            
            logger.info(f"准备添加文档到向量库: 标题={title}, 内容长度={len(content)}")
            
            return self.vector_store.add_document(
                doc_id=f"doc_{document_id}",
                content=content,
                metadata=metadata
            )
            
        except Exception as e:
            logger.exception(f"同步文档异常: {e}")
            return False
    
    def sync_bitable(self, app_token: str, table_id: str, user_info: Dict) -> bool:
        """同步多维表格到向量库"""
        try:
            # 获取表格记录
            records = self.feishu.get_bitable_records(app_token, table_id)
            if not records:
                logger.warning(f"表格 {table_id} 没有记录")
                return False
            
            # 添加到向量库
            metadata = {
                "source_type": "bitable",
                "sync_by": user_info.get("user_id", "unknown"),
                "sync_time": str(__import__("datetime").datetime.now())
            }
            
            return self.vector_store.add_bitable_data(
                app_token=app_token,
                table_id=table_id,
                records=records,
                metadata=metadata
            )
            
        except Exception as e:
            logger.exception(f"同步表格异常: {e}")
            return False


# 全局RAG引擎实例
rag_engine = RAGEngine()

