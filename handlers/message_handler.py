"""消息处理器"""
from loguru import logger
from typing import Dict
from core.feishu_client import feishu_client
from core.rag_engine import rag_engine
from core.llm_service import llm_service
import json


class MessageHandler:
    """飞书消息处理"""
    
    def __init__(self):
        """初始化处理器"""
        self.feishu = feishu_client
        self.rag = rag_engine
        self.llm = llm_service
    
    def handle_message_receive(self, event_data: Dict) -> bool:
        """处理接收到的消息"""
        try:
            logger.info(f"开始处理消息事件，原始数据: {event_data}")
            
            message = event_data.get("message", {})
            sender = event_data.get("sender", {})
            
            # 提取消息信息
            message_id = message.get("message_id")
            message_type = message.get("message_type")
            content = message.get("content")
            chat_type = message.get("chat_type")
            
            sender_id = sender.get("sender_id", {}).get("open_id")
            
            logger.info(f"收到消息: message_id={message_id}, type={message_type}, content={content}, from={sender_id}")
            
            # 只处理文本消息
            if message_type != "text":
                self.feishu.reply_message(message_id, "抱歉，我目前只能处理文本消息。")
                return True
            
            # 解析消息内容
            try:
                content_dict = json.loads(content)
                text = content_dict.get("text", "").strip()
            except:
                text = content.strip()
            
            if not text:
                return True
            
            # 提取 chat_id
            chat_id = message.get("chat_id")
            
            logger.info(f"准备处理消息: text={text}, chat_id={chat_id}, chat_type={chat_type}")
            
            # 处理命令
            if text.startswith("/"):
                logger.info(f"检测到命令: {text}")
                result = self._handle_command(message_id, sender_id, text, chat_id, chat_type)
                logger.info(f"命令处理完成: {result}")
                return result
            
            # 处理普通问答
            return self._handle_question(message_id, sender_id, text, chat_id, chat_type)
            
        except Exception as e:
            logger.exception(f"处理消息异常: {e}")
            return False
    
    def _send_response(self, message_id: str, chat_id: str, chat_type: str, text: str) -> bool:
        """根据聊天类型发送响应消息"""
        try:
            logger.info(f"_send_response 调用: chat_type={chat_type}, chat_id={chat_id}, 文本长度={len(text)}")
            
            if chat_type == "group":
                # 群聊：发送消息到群
                logger.info(f"群聊模式，发送消息到 chat_id={chat_id}")
                result = self.feishu.send_text_message(chat_id, text, receive_id_type="chat_id")
                logger.info(f"发送结果: {result}")
                return result
            else:
                # 私聊：回复消息
                logger.info(f"私聊模式，回复 message_id={message_id}")
                result = self.feishu.reply_message(message_id, text)
                logger.info(f"回复结果: {result}")
                return result
        except Exception as e:
            logger.exception(f"_send_response 发送消息异常: {e}")
            return False
    
    def _handle_command(self, message_id: str, sender_id: str, command: str, chat_id: str, chat_type: str) -> bool:
        """处理命令"""
        parts = command[1:].split()
        cmd = parts[0].lower() if parts else ""
        
        if cmd == "help":
            help_text = """🤖 智能助手使用指南

📝 基础功能：
直接向我提问，我会基于飞书中的文档和数据为您解答。

🔧 命令列表：
/help - 显示帮助信息
/sync_doc <文档ID> - 同步飞书文档到知识库
/sync_table <应用token> <表格ID> - 同步多维表格
/list_docs - 列出所有已同步的文档
/view_doc <文档ID> - 查看指定文档的内容
/stats - 查看知识库统计信息

💡 使用示例：
• "列出本季度所有被投企业的营收数据"
• "从XX文档中提取市场拓展要点"
• "企业A的最新估值是多少？"

如有问题，请联系管理员。"""
            
            self._send_response(message_id, chat_id, chat_type, help_text)
            return True
        
        elif cmd == "sync_doc":
            logger.info(f"收到 sync_doc 命令: parts={parts}")
            
            if len(parts) < 2:
                self._send_response(message_id, chat_id, chat_type, "❌ 用法: /sync_doc <文档ID>")
                return True
            
            doc_id = parts[1]
            logger.info(f"准备同步文档: doc_id={doc_id}")
            
            # 先删除旧文档（如果存在）
            from core.vector_store import vector_store
            logger.info(f"检查并删除旧文档...")
            vector_store.delete_document_by_document_id(doc_id)
            
            self._send_response(message_id, chat_id, chat_type, f"⏳ 正在同步文档 {doc_id}...")
            logger.info(f"已发送'正在同步'消息")
            
            user_info = {"user_id": sender_id}
            logger.info(f"调用 rag.sync_feishu_document...")
            success = self.rag.sync_feishu_document(doc_id, user_info)
            logger.info(f"sync_feishu_document 返回: {success}")
            
            if success:
                result_msg = f"✅ 文档 {doc_id} 同步成功！"
                logger.info(f"准备发送成功消息: {result_msg}")
                send_result = self._send_response(message_id, chat_id, chat_type, result_msg)
                logger.info(f"成功消息发送结果: {send_result}")
            else:
                self._send_response(message_id, chat_id, chat_type, f"❌ 文档 {doc_id} 同步失败，请检查文档ID和权限。")
            
            return True
        
        elif cmd == "sync_table":
            if len(parts) < 3:
                self._send_response(message_id, chat_id, chat_type, "❌ 用法: /sync_table <应用token> <表格ID>")
                return True
            
            app_token = parts[1]
            table_id = parts[2]
            self._send_response(message_id, chat_id, chat_type, f"⏳ 正在同步表格...")
            
            user_info = {"user_id": sender_id}
            success = self.rag.sync_bitable(app_token, table_id, user_info)
            
            if success:
                self._send_response(message_id, chat_id, chat_type, f"✅ 表格同步成功！")
            else:
                self._send_response(message_id, chat_id, chat_type, f"❌ 表格同步失败，请检查参数和权限。")
            
            return True
        
        elif cmd == "stats":
            from core.vector_store import vector_store
            stats = vector_store.get_collection_stats()
            
            stats_text = f"""📊 知识库统计信息

📚 文档总数: {stats['total_documents']}
🗄️ 集合名称: {stats['collection_name']}

💾 系统正常运行中"""
            
            self._send_response(message_id, chat_id, chat_type, stats_text)
            return True
        
        elif cmd == "list_docs":
            from core.vector_store import vector_store
            docs = vector_store.list_documents()
            
            if not docs:
                self._send_response(message_id, chat_id, chat_type, "📭 知识库中还没有文档，使用 /sync_doc 同步文档")
                return True
            
            docs_text = "📚 已同步的文档列表：\n\n"
            for i, doc in enumerate(docs, 1):
                # 优先显示 document_id（飞书原始ID），更友好
                display_id = doc.get('document_id', '')
                # 如果没有 document_id，使用 doc_id
                if not display_id:
                    display_id = doc.get('doc_id', '')
                
                title = doc.get('title', '未命名')
                sync_time = doc.get('sync_time', '')
                
                # 截取时间的日期部分
                if sync_time and len(sync_time) > 10:
                    sync_time = sync_time[:10]
                
                docs_text += f"{i}. [{title}]\n"
                docs_text += f"   📄 ID: {display_id}\n"
                if sync_time:
                    docs_text += f"   📅 同步时间: {sync_time}\n"
                docs_text += "\n"
            
            docs_text += "💡 使用 /view_doc <文档ID> 查看文档内容"
            
            self._send_response(message_id, chat_id, chat_type, docs_text)
            return True
        
        elif cmd == "view_doc":
            if len(parts) < 2:
                self._send_response(message_id, chat_id, chat_type, "❌ 用法: /view_doc <文档ID>")
                return True
            
            from core.vector_store import vector_store
            doc_id_input = parts[1]
            
            logger.info(f"尝试查找文档: 输入ID={doc_id_input}")
            
            # 使用新方法直接按 document_id 获取完整文档（所有chunks）
            doc = vector_store.get_document_by_document_id(doc_id_input)
            
            if not doc:
                logger.error(f"未找到文档: {doc_id_input}")
                self._send_response(message_id, chat_id, chat_type, f"❌ 未找到文档: {doc_id_input}\n使用 /list_docs 查看所有已同步的文档")
                return True
            
            content = doc.get('content', '')
            title = doc.get('title', '未命名文档')
            chunks_count = doc.get('chunks_count', 0)
            
            logger.info(f"找到文档 {doc_id_input}，标题: {title}，共 {chunks_count} 个分块，总长度: {len(content)}")
            
            # 限制显示长度，避免消息过长
            max_length = 2000
            if len(content) > max_length:
                content = content[:max_length] + f"\n\n... (还有 {len(content) - max_length} 字符未显示)"
            
            view_text = f"""📄 文档内容

标题: {title}
ID: {doc_id_input}
分块数: {chunks_count}

{'─' * 30}

{content}

{'─' * 30}

💡 可以直接向我提问文档内容"""
            
            self._send_response(message_id, chat_id, chat_type, view_text)
            return True
        
        else:
            self._send_response(message_id, chat_id, chat_type, f"❌ 未知命令: {cmd}\n输入 /help 查看帮助")
            return True
    
    def _handle_question(self, message_id: str, sender_id: str, question: str, chat_id: str, chat_type: str) -> bool:
        """处理问答"""
        try:
            # 发送"思考中"提示
            self._send_response(message_id, chat_id, chat_type, "🤔 让我想想...")
            
            # 获取用户权限信息
            user_permissions = self._get_user_permissions(sender_id)
            
            # 使用RAG引擎处理查询
            result = self.rag.query(question, user_permissions)
            
            # 格式化回复
            answer = result.get("answer", "抱歉，我无法回答这个问题。")
            sources = result.get("sources", [])
            
            # 构建回复消息
            reply_text = answer
            
            # 如果有来源，添加引用
            if sources:
                reply_text += "\n\n📎 参考来源："
                for i, source in enumerate(sources[:3], 1):  # 最多显示3个来源
                    source_name = source.get("title") or source.get("source_type", "未知")
                    reply_text += f"\n{i}. {source_name}"
            
            # 发送回复
            self._send_response(message_id, chat_id, chat_type, reply_text)
            
            return True
            
        except Exception as e:
            logger.exception(f"处理问答异常: {e}")
            self._send_response(message_id, chat_id, chat_type, "❌ 抱歉，处理您的问题时出现错误。")
            return False
    
    def _get_user_permissions(self, user_id: str) -> Dict:
        """获取用户权限（简化版）"""
        # TODO: 实现真实的权限检查逻辑
        # 这里应该查询飞书API，获取用户的部门、角色等信息
        # 然后根据这些信息确定用户可以访问哪些文档和数据
        
        user_info = self.feishu.get_user_info(user_id)
        
        return {
            "user_id": user_id,
            "departments": user_info.get("department_ids", []) if user_info else [],
            "accessible_docs": []  # 可访问的文档ID列表
        }
    
    def send_card_message(self, receive_id: str, title: str, content: str, 
                         elements: list = None) -> bool:
        """发送卡片消息"""
        card = {
            "config": {
                "wide_screen_mode": True
            },
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": title
                },
                "template": "blue"
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": content
                    }
                }
            ]
        }
        
        # 添加自定义元素
        if elements:
            card["elements"].extend(elements)
        
        return self.feishu.send_card_message(receive_id, card)


# 全局消息处理器实例
message_handler = MessageHandler()

