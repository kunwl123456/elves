"""向量数据库封装"""
import chromadb
from loguru import logger
from typing import List, Dict, Optional
from config import settings
from core.llm_service import llm_service


class VectorStore:
    """向量数据库管理"""
    
    def __init__(self):
        """初始化ChromaDB客户端"""
        # 使用新版 API：PersistentClient
        self.client = chromadb.PersistentClient(
            path=settings.CHROMA_PERSIST_DIRECTORY
        )
        
        # 创建默认集合
        self.collection = self.client.get_or_create_collection(
            name="feishu_documents",
            metadata={"description": "飞书文档知识库"}
        )
        
        logger.info(f"向量数据库初始化完成，文档数量: {self.collection.count()}")
    
    def add_document(self, doc_id: str, content: str, metadata: Dict) -> bool:
        """添加文档到向量库"""
        try:
            # 文档分块
            chunks = self._split_text(content)
            
            # 生成向量并添加
            for i, chunk in enumerate(chunks):
                embedding = llm_service.get_embedding(chunk)
                if not embedding:
                    logger.warning(f"文档 {doc_id} 的第 {i} 块生成向量失败")
                    continue
                
                chunk_id = f"{doc_id}_chunk_{i}"
                chunk_metadata = {
                    **metadata,
                    "chunk_index": i,
                    "parent_doc_id": doc_id
                }
                
                self.collection.add(
                    ids=[chunk_id],
                    embeddings=[embedding],
                    documents=[chunk],
                    metadatas=[chunk_metadata]
                )
            
            logger.info(f"文档 {doc_id} 已添加到向量库，共 {len(chunks)} 块")
            return True
            
        except Exception as e:
            logger.exception(f"添加文档异常: {e}")
            return False
    
    def search(self, query: str, n_results: int = 5, 
               filters: Optional[Dict] = None) -> List[Dict]:
        """搜索相关文档"""
        try:
            # 生成查询向量
            query_embedding = llm_service.get_embedding(query)
            if not query_embedding:
                logger.error("生成查询向量失败")
                return []
            
            # 构建查询参数
            search_kwargs = {
                "query_embeddings": [query_embedding],
                "n_results": n_results
            }
            
            # 添加元数据过滤
            if filters:
                search_kwargs["where"] = filters
            
            # 执行搜索
            results = self.collection.query(**search_kwargs)
            
            # 格式化结果
            documents = []
            if results["ids"] and len(results["ids"]) > 0:
                for i in range(len(results["ids"][0])):
                    documents.append({
                        "id": results["ids"][0][i],
                        "content": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i],
                        "distance": results["distances"][0][i] if "distances" in results else None
                    })
            
            logger.info(f"搜索到 {len(documents)} 个相关文档片段")
            return documents
            
        except Exception as e:
            logger.exception(f"搜索文档异常: {e}")
            return []
    
    def delete_document(self, doc_id: str) -> bool:
        """删除文档"""
        try:
            # 查找所有相关的chunk
            results = self.collection.get(
                where={"parent_doc_id": doc_id}
            )
            
            if results["ids"]:
                self.collection.delete(ids=results["ids"])
                logger.info(f"已删除文档 {doc_id} 及其所有分块")
                return True
            else:
                logger.warning(f"未找到文档 {doc_id}")
                return False
                
        except Exception as e:
            logger.exception(f"删除文档异常: {e}")
            return False
    
    def update_document(self, doc_id: str, content: str, metadata: Dict) -> bool:
        """更新文档"""
        # 先删除后添加
        self.delete_document(doc_id)
        return self.add_document(doc_id, content, metadata)
    
    def get_collection_stats(self) -> Dict:
        """获取集合统计信息"""
        return {
            "total_documents": self.collection.count(),
            "collection_name": self.collection.name
        }
    
    def list_documents(self, limit: int = 100) -> List[Dict]:
        """列出所有已同步的文档"""
        try:
            result = self.collection.get(
                limit=limit,
                include=["metadatas", "documents"]
            )
            
            docs = []
            if result and result.get("ids"):
                for i, doc_id in enumerate(result["ids"]):
                    metadata = result["metadatas"][i] if result.get("metadatas") else {}
                    content = result["documents"][i] if result.get("documents") else ""
                    
                    # 只返回文档类型（不包括分块）
                    if metadata.get("source_type") == "document" and not metadata.get("chunk_index"):
                        docs.append({
                            "doc_id": doc_id,
                            "document_id": metadata.get("document_id", ""),
                            "title": metadata.get("title", "未命名文档"),
                            "sync_time": metadata.get("sync_time", ""),
                            "sync_by": metadata.get("sync_by", ""),
                            "content_preview": content[:100] + "..." if len(content) > 100 else content
                        })
            
            return docs
            
        except Exception as e:
            logger.exception(f"获取文档列表异常: {e}")
            return []
    
    def get_document(self, doc_id: str) -> Optional[Dict]:
        """获取指定文档的完整内容"""
        try:
            result = self.collection.get(
                ids=[doc_id],
                include=["metadatas", "documents"]
            )
            
            if result and result.get("ids") and len(result["ids"]) > 0:
                metadata = result["metadatas"][0] if result.get("metadatas") else {}
                content = result["documents"][0] if result.get("documents") else ""
                
                return {
                    "doc_id": doc_id,
                    "document_id": metadata.get("document_id", ""),
                    "title": metadata.get("title", "未命名文档"),
                    "sync_time": metadata.get("sync_time", ""),
                    "sync_by": metadata.get("sync_by", ""),
                    "content": content
                }
            
            return None
            
        except Exception as e:
            logger.exception(f"获取文档异常: {e}")
            return None
    
    def delete_document_by_document_id(self, document_id: str) -> bool:
        """根据飞书文档ID删除文档及其所有分块"""
        try:
            # 查找所有相关的文档和分块
            result = self.collection.get(
                include=["metadatas"]
            )
            
            ids_to_delete = []
            if result and result.get("ids"):
                for i, meta in enumerate(result["metadatas"]):
                    if meta and meta.get("document_id") == document_id:
                        ids_to_delete.append(result["ids"][i])
            
            if ids_to_delete:
                self.collection.delete(ids=ids_to_delete)
                logger.info(f"已删除文档 {document_id} 及其 {len(ids_to_delete)} 个分块")
                return True
            else:
                logger.warning(f"未找到文档: {document_id}")
                return False
                
        except Exception as e:
            logger.exception(f"删除文档异常: {e}")
            return False
    
    def get_document_by_document_id(self, document_id: str) -> Optional[Dict]:
        """根据飞书文档ID获取完整文档内容（所有chunks合并）"""
        try:
            # 查找所有相关的chunks
            result = self.collection.get(
                include=["metadatas", "documents"]
            )
            
            chunks = []
            metadata = None
            
            if result and result.get("ids"):
                for i, meta in enumerate(result["metadatas"]):
                    if meta and meta.get("document_id") == document_id:
                        chunk_index = meta.get("chunk_index", 0)
                        content = result["documents"][i] if result.get("documents") else ""
                        chunks.append((chunk_index, content, meta))
            
            if not chunks:
                logger.warning(f"未找到文档: {document_id}")
                return None
            
            # 按 chunk_index 排序
            chunks.sort(key=lambda x: x[0])
            
            # 合并所有 chunks 的内容
            full_content = "\n".join([chunk[1] for chunk in chunks])
            
            # 使用第一个 chunk 的元数据
            metadata = chunks[0][2] if chunks else {}
            
            logger.info(f"找到文档 {document_id}，共 {len(chunks)} 个分块，总长度: {len(full_content)}")
            
            return {
                "document_id": document_id,
                "title": metadata.get("title", "未命名文档"),
                "sync_time": metadata.get("sync_time", ""),
                "sync_by": metadata.get("sync_by", ""),
                "content": full_content,
                "chunks_count": len(chunks)
            }
            
        except Exception as e:
            logger.exception(f"获取文档异常: {e}")
            return None
    
    def _split_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """文本分块"""
        if not text:
            return []
        
        chunks = []
        start = 0
        text_length = len(text)
        
        while start < text_length:
            end = start + chunk_size
            
            # 如果不是最后一块，尝试在句号、换行符等处分割
            if end < text_length:
                # 查找最近的句子结束位置
                for sep in ["。\n", "。", "\n\n", "\n", "；", "；\n"]:
                    sep_pos = text.rfind(sep, start, end)
                    if sep_pos != -1:
                        end = sep_pos + len(sep)
                        break
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            # 下一块的开始位置（考虑重叠）
            start = end - overlap if end < text_length else text_length
        
        return chunks
    
    def add_bitable_data(self, app_token: str, table_id: str, 
                        records: List[Dict], metadata: Dict) -> bool:
        """添加多维表格数据到向量库"""
        try:
            for record in records:
                record_id = record.get("record_id", "")
                fields = record.get("fields", {})
                
                # 将记录转换为文本
                text_parts = [f"{k}: {v}" for k, v in fields.items()]
                content = "\n".join(text_parts)
                
                # 添加到向量库
                record_metadata = {
                    **metadata,
                    "source_type": "bitable",
                    "app_token": app_token,
                    "table_id": table_id,
                    "record_id": record_id
                }
                
                self.add_document(
                    doc_id=f"bitable_{app_token}_{table_id}_{record_id}",
                    content=content,
                    metadata=record_metadata
                )
            
            logger.info(f"已添加 {len(records)} 条表格记录到向量库")
            return True
            
        except Exception as e:
            logger.exception(f"添加表格数据异常: {e}")
            return False


# 全局向量库实例
vector_store = VectorStore()

