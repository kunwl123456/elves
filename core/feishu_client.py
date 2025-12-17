"""飞书API客户端封装"""
import lark_oapi as lark
from lark_oapi.api.im.v1 import *
from lark_oapi.api.docx.v1 import *
from lark_oapi.api.bitable.v1 import *
from lark_oapi.api.drive.v1 import *
from loguru import logger
from typing import Dict, List, Optional, Any
from config import settings
import base64
import hashlib
import json
from Crypto.Cipher import AES


class FeishuClient:
    """飞书开放平台客户端"""
    
    def __init__(self):
        """初始化客户端"""
        self.client = lark.Client.builder() \
            .app_id(settings.FEISHU_APP_ID) \
            .app_secret(settings.FEISHU_APP_SECRET) \
            .log_level(lark.LogLevel.DEBUG if settings.DEBUG else lark.LogLevel.INFO) \
            .build()
    
    # ==================== 消息相关 ====================
    
    def send_text_message(self, receive_id: str, text: str, receive_id_type: str = "open_id") -> bool:
        """发送文本消息"""
        try:
            # 使用 json.dumps 确保正确的 JSON 格式
            content = json.dumps({"text": text}, ensure_ascii=False)
            
            request = CreateMessageRequest.builder() \
                .receive_id_type(receive_id_type) \
                .request_body(
                    CreateMessageRequestBody.builder()
                    .receive_id(receive_id)
                    .msg_type("text")
                    .content(content)
                    .build()
                ) \
                .build()
            
            response = self.client.im.v1.message.create(request)
            
            if not response.success():
                logger.error(f"发送消息失败: {response.code} - {response.msg}")
                return False
            
            logger.info(f"消息发送成功: {response.data.message_id}")
            return True
            
        except Exception as e:
            logger.exception(f"发送消息异常: {e}")
            return False
    
    def send_card_message(self, receive_id: str, card_content: Dict, receive_id_type: str = "open_id") -> bool:
        """发送卡片消息"""
        try:
            request = CreateMessageRequest.builder() \
                .receive_id_type(receive_id_type) \
                .request_body(
                    CreateMessageRequestBody.builder()
                    .receive_id(receive_id)
                    .msg_type("interactive")
                    .content(str(card_content))
                    .build()
                ) \
                .build()
            
            response = self.client.im.v1.message.create(request)
            
            if not response.success():
                logger.error(f"发送卡片消息失败: {response.code} - {response.msg}")
                return False
            
            return True
            
        except Exception as e:
            logger.exception(f"发送卡片消息异常: {e}")
            return False
    
    def reply_message(self, message_id: str, text: str) -> bool:
        """回复消息"""
        try:
            logger.info(f"📤 准备回复消息: message_id={message_id}, 内容长度={len(text)}")
            
            # 使用 json.dumps 确保正确的 JSON 格式
            content = json.dumps({"text": text}, ensure_ascii=False)
            
            request = ReplyMessageRequest.builder() \
                .message_id(message_id) \
                .request_body(
                    ReplyMessageRequestBody.builder()
                    .msg_type("text")
                    .content(content)
                    .build()
                ) \
                .build()
            
            response = self.client.im.v1.message.reply(request)
            
            if not response.success():
                logger.error(f"回复消息失败: {response.code} - {response.msg}")
                return False
            
            logger.info(f"回复消息成功: message_id={message_id}")
            return True
            
        except Exception as e:
            logger.exception(f"回复消息异常: {e}")
            return False
    
    # ==================== 文档相关 ====================
    
    def get_document_content(self, document_id: str) -> Optional[Dict]:
        """获取文档内容（返回包含标题和内容的字典）"""
        try:
            logger.info(f"📄 开始获取文档内容: document_id={document_id}")
            
            # 第1步：获取文档元信息（包括标题）
            request = GetDocumentRequest.builder() \
                .document_id(document_id) \
                .build()
            
            response = self.client.docx.v1.document.get(request)
            
            if not response.success():
                logger.error(f"获取文档失败: {response.code} - {response.msg}")
                return None
            
            logger.info(f"✅ 文档元信息获取成功")
            
            # 提取标题
            title = "未命名文档"
            if hasattr(response.data, 'document') and hasattr(response.data.document, 'title'):
                title = response.data.document.title or "未命名文档"
            
            logger.info(f"📄 文档标题: {title}")
            
            # 第2步：获取文档blocks（内容）
            blocks_request = ListDocumentBlockRequest.builder() \
                .document_id(document_id) \
                .page_size(500) \
                .build()
            
            blocks_response = self.client.docx.v1.document_block.list(blocks_request)
            
            if not blocks_response.success():
                logger.error(f"获取文档blocks失败: {blocks_response.code} - {blocks_response.msg}")
                return {"title": title, "content": f"# {title}\n"}
            
            logger.info(f"✅ 文档blocks获取成功，数量: {len(blocks_response.data.items) if blocks_response.data.items else 0}")
            
            # 提取内容
            content_parts = [f"# {title}\n"]
            
            if blocks_response.data.items:
                for i, block in enumerate(blocks_response.data.items):
                    block_text = self._extract_block_text(block)
                    if block_text:
                        content_parts.append(block_text)
                        logger.debug(f"Block[{i}]: 提取了 {len(block_text)} 字符")
            
            content = "\n".join(content_parts)
            
            logger.info(f"✅ 成功提取文档内容，标题: {title}, 内容长度: {len(content)} 字符")
            
            return {
                "title": title,
                "content": content
            }
            
        except Exception as e:
            logger.exception(f"获取文档异常: {e}")
            return None
    
    def _extract_document_text_with_title(self, document_data) -> Dict:
        """从文档数据中提取标题和纯文本"""
        try:
            title = ""
            text_parts = []
            
            # 方法1: 尝试从document属性获取
            if hasattr(document_data, 'document'):
                doc = document_data.document
                logger.debug(f"找到document属性: {type(doc)}")
                
                # 获取标题
                if hasattr(doc, 'title'):
                    title = getattr(doc.title, 'text', str(doc.title)) if doc.title else ''
                    if title:
                        text_parts.append(f"# {title}")
                        logger.info(f"文档标题: {title}")
            
            # 方法2: 尝试从blocks属性获取
            if hasattr(document_data, 'blocks'):
                logger.debug(f"找到blocks属性，数量: {len(document_data.blocks)}")
                for block in document_data.blocks:
                    block_text = self._extract_block_text(block)
                    if block_text:
                        text_parts.append(block_text)
            
            # 方法3: 尝试直接转字符串
            if not text_parts:
                logger.warning("无法从标准属性提取内容，尝试转换为字符串")
                text_parts.append(str(document_data))
            
            content = "\n".join(text_parts)
            logger.debug(f"提取到的文本长度: {len(content)}")
            
            return {
                "title": title or "未命名文档",
                "content": content
            }
            
        except Exception as e:
            logger.exception(f"解析文档文本异常: {e}")
            return {"title": "未命名文档", "content": ""}
    
    def _extract_document_text(self, document_data) -> str:
        """从文档数据中提取纯文本（向后兼容）"""
        result = self._extract_document_text_with_title(document_data)
        return result.get("content", "")
    
    def _extract_block_text(self, block) -> str:
        """从block中提取文本"""
        try:
            text_parts = []
            
            # 打印block结构以便调试
            block_type = getattr(block, 'block_type', 'unknown')
            logger.debug(f"提取 block 文本: type={block_type}")
            
            # 尝试获取 text 属性
            if hasattr(block, 'text'):
                text_obj = block.text
                if text_obj:
                    # text 可能有 elements 属性
                    if hasattr(text_obj, 'elements'):
                        for elem in text_obj.elements:
                            if hasattr(elem, 'text_run'):
                                text_run = elem.text_run
                                if hasattr(text_run, 'content'):
                                    content = text_run.content
                                    text_parts.append(content)
                                    logger.debug(f"  → 提取到文本: {content[:50]}...")
                    # 或者 text 本身就是字符串
                    elif isinstance(text_obj, str):
                        text_parts.append(text_obj)
            
            result = "".join(text_parts)
            if result:
                logger.debug(f"  ✓ Block 提取结果: {len(result)} 字符")
            else:
                logger.debug(f"  ✗ Block 未提取到内容")
            
            return result
        except Exception as e:
            logger.debug(f"  ✗ 提取block文本异常: {e}")
            return ""
    
    def create_document(self, title: str, content: str, folder_token: str = "") -> Optional[str]:
        """创建文档"""
        try:
            request = CreateDocumentRequest.builder() \
                .request_body(
                    CreateDocumentRequestBody.builder()
                    .title(title)
                    .folder_token(folder_token)
                    .build()
                ) \
                .build()
            
            response = self.client.docx.v1.document.create(request)
            
            if not response.success():
                logger.error(f"创建文档失败: {response.code} - {response.msg}")
                return None
            
            return response.data.document.document_id
            
        except Exception as e:
            logger.exception(f"创建文档异常: {e}")
            return None
    
    # ==================== 多维表格相关 ====================
    
    def get_bitable_records(self, app_token: str, table_id: str, 
                           filter_formula: str = "", page_size: int = 500) -> List[Dict]:
        """获取多维表格记录"""
        try:
            all_records = []
            page_token = None
            
            while True:
                request = ListAppTableRecordRequest.builder() \
                    .app_token(app_token) \
                    .table_id(table_id) \
                    .page_size(page_size) \
                    .filter(filter_formula) \
                    .build()
                
                if page_token:
                    request.page_token = page_token
                
                response = self.client.bitable.v1.app_table_record.list(request)
                
                if not response.success():
                    logger.error(f"获取表格记录失败: {response.code} - {response.msg}")
                    break
                
                if response.data.items:
                    all_records.extend([
                        {
                            "record_id": item.record_id,
                            "fields": item.fields
                        }
                        for item in response.data.items
                    ])
                
                if not response.data.has_more:
                    break
                
                page_token = response.data.page_token
            
            return all_records
            
        except Exception as e:
            logger.exception(f"获取表格记录异常: {e}")
            return []
    
    def update_bitable_record(self, app_token: str, table_id: str, 
                             record_id: str, fields: Dict) -> bool:
        """更新多维表格记录"""
        try:
            request = UpdateAppTableRecordRequest.builder() \
                .app_token(app_token) \
                .table_id(table_id) \
                .record_id(record_id) \
                .request_body(
                    AppTableRecord.builder()
                    .fields(fields)
                    .build()
                ) \
                .build()
            
            response = self.client.bitable.v1.app_table_record.update(request)
            return response.success()
            
        except Exception as e:
            logger.exception(f"更新表格记录异常: {e}")
            return False
    
    def create_bitable_record(self, app_token: str, table_id: str, fields: Dict) -> Optional[str]:
        """创建多维表格记录"""
        try:
            request = CreateAppTableRecordRequest.builder() \
                .app_token(app_token) \
                .table_id(table_id) \
                .request_body(
                    AppTableRecord.builder()
                    .fields(fields)
                    .build()
                ) \
                .build()
            
            response = self.client.bitable.v1.app_table_record.create(request)
            
            if not response.success():
                return None
            
            return response.data.record.record_id
            
        except Exception as e:
            logger.exception(f"创建表格记录异常: {e}")
            return None
    
    # ==================== 用户相关 ====================
    
    def get_user_info(self, user_id: str, user_id_type: str = "open_id") -> Optional[Dict]:
        """获取用户信息"""
        try:
            from lark_oapi.api.contact.v3 import GetUserRequest
            
            request = GetUserRequest.builder() \
                .user_id(user_id) \
                .user_id_type(user_id_type) \
                .build()
            
            response = self.client.contact.v3.user.get(request)
            
            if not response.success():
                logger.error(f"获取用户信息失败: {response.code} - {response.msg}")
                return None
            
            user = response.data.user
            return {
                "user_id": user.user_id,
                "name": user.name,
                "email": user.email,
                "department_ids": user.department_ids
            }
            
        except Exception as e:
            logger.exception(f"获取用户信息异常: {e}")
            return None
    
    # ==================== 云空间相关 ====================
    
    def download_file(self, file_token: str) -> Optional[bytes]:
        """下载云空间文件"""
        try:
            request = DownloadFileRequest.builder() \
                .file_token(file_token) \
                .build()
            
            response = self.client.drive.v1.file.download(request)
            
            if not response.success():
                logger.error(f"下载文件失败: {response.code} - {response.msg}")
                return None
            
            return response.file.read()
            
        except Exception as e:
            logger.exception(f"下载文件异常: {e}")
            return None
    
    def upload_file(self, file_name: str, file_data: bytes, parent_type: str = "explorer", 
                   parent_node: str = "") -> Optional[str]:
        """上传文件到云空间"""
        try:
            from lark_oapi.api.drive.v1 import UploadAllFileRequest
            
            request = UploadAllFileRequest.builder() \
                .request_body(
                    UploadAllFileRequestBody.builder()
                    .file_name(file_name)
                    .parent_type(parent_type)
                    .parent_node(parent_node)
                    .size(len(file_data))
                    .file(file_data)
                    .build()
                ) \
                .build()
            
            response = self.client.drive.v1.file.upload_all(request)
            
            if not response.success():
                logger.error(f"上传文件失败: {response.code} - {response.msg}")
                return None
            
            return response.data.file_token
            
        except Exception as e:
            logger.exception(f"上传文件异常: {e}")
            return None


def decrypt_message(encrypt_str: str, encrypt_key: str) -> str:
    """
    解密飞书加密消息
    
    Args:
        encrypt_str: 加密字符串
        encrypt_key: 加密密钥
        
    Returns:
        解密后的JSON字符串
    """
    try:
        # Base64 解码
        encrypt_data = base64.b64decode(encrypt_str)
        
        # 生成key
        key = hashlib.sha256(encrypt_key.encode()).digest()
        
        # 提取 iv 和密文
        iv = encrypt_data[:16]
        cipher_text = encrypt_data[16:]
        
        # AES-256-CBC 解密
        cipher = AES.new(key, AES.MODE_CBC, iv)
        decrypted = cipher.decrypt(cipher_text)
        
        # 去除 PKCS7 padding
        pad = decrypted[-1]
        decrypted = decrypted[:-pad]
        
        return decrypted.decode('utf-8')
        
    except Exception as e:
        logger.error(f"解密消息失败: {e}")
        raise


# 全局客户端实例
feishu_client = FeishuClient()

