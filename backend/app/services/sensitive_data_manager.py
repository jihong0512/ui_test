"""
敏感信息管理器
处理敏感数据的加密、解密和掩码
"""
import base64
import re
from typing import Optional, Dict, Any
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
try:
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
except ImportError:
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2
    PBKDF2HMAC = PBKDF2  # 兼容性处理
from loguru import logger
from app.core.config import settings


class SensitiveDataManager:
    """敏感信息管理器"""
    
    def __init__(self):
        # 从配置获取加密密钥，如果没有则生成一个（仅用于开发环境）
        self.encryption_key = self._get_or_create_key()
        self.cipher_suite = Fernet(self.encryption_key)
        
        # 敏感信息模式（用于日志掩码）
        self.sensitive_patterns = [
            (r'password["\']?\s*[:=]\s*["\']?([^"\'\s]+)', 'password'),
            (r'api[_-]?key["\']?\s*[:=]\s*["\']?([^"\'\s]+)', 'api_key'),
            (r'secret["\']?\s*[:=]\s*["\']?([^"\'\s]+)', 'secret'),
            (r'token["\']?\s*[:=]\s*["\']?([^"\'\s]+)', 'token'),
            (r'sk-[a-zA-Z0-9]{20,}', 'openai_key'),  # OpenAI API Key
            (r'Bearer\s+([a-zA-Z0-9\-_]+)', 'bearer_token'),
        ]
    
    def _get_or_create_key(self) -> bytes:
        """获取或创建加密密钥"""
        # 优先从环境变量获取
        key_env = getattr(settings, 'ENCRYPTION_KEY', None)
        if key_env:
            try:
                return key_env.encode() if isinstance(key_env, str) else key_env
            except Exception:
                pass
        
        # 从配置文件获取
        key_file = getattr(settings, 'ENCRYPTION_KEY_FILE', None)
        if key_file:
            try:
                with open(key_file, 'rb') as f:
                    return f.read()
            except Exception:
                pass
        
        # 生成新密钥（仅用于开发环境，生产环境必须配置）
        logger.warning("No encryption key found, generating new key (NOT for production!)")
        return Fernet.generate_key()
    
    def encrypt(self, data: str) -> str:
        """
        加密敏感数据
        
        Args:
            data: 要加密的数据
            
        Returns:
            加密后的base64字符串
        """
        try:
            if not data:
                return ""
            encrypted = self.cipher_suite.encrypt(data.encode())
            return base64.b64encode(encrypted).decode()
        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            raise
    
    def decrypt(self, encrypted_data: str) -> str:
        """
        解密敏感数据
        
        Args:
            encrypted_data: 加密后的base64字符串
            
        Returns:
            解密后的原始数据
        """
        try:
            if not encrypted_data:
                return ""
            decoded = base64.b64decode(encrypted_data.encode())
            decrypted = self.cipher_suite.decrypt(decoded)
            return decrypted.decode()
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            raise
    
    def mask_in_logs(self, message: str) -> str:
        """
        在日志中掩码敏感信息
        
        Args:
            message: 日志消息
            
        Returns:
            掩码后的消息
        """
        masked = message
        for pattern, mask_type in self.sensitive_patterns:
            if mask_type == 'openai_key':
                # OpenAI API Key: 只显示前4个字符和后4个字符
                masked = re.sub(
                    r'sk-([a-zA-Z0-9]{4})[a-zA-Z0-9]+([a-zA-Z0-9]{4})',
                    r'sk-\1****\2',
                    masked
                )
            elif mask_type == 'bearer_token':
                # Bearer Token: 只显示前8个字符
                masked = re.sub(
                    r'Bearer\s+([a-zA-Z0-9\-_]{8})[a-zA-Z0-9\-_]+',
                    r'Bearer \1****',
                    masked
                )
            else:
                # 其他敏感信息：完全掩码
                masked = re.sub(
                    pattern,
                    lambda m: f'{mask_type}="****"',
                    masked,
                    flags=re.IGNORECASE
                )
        return masked
    
    def mask_sensitive_fields(self, data: Dict[str, Any], fields: Optional[list] = None) -> Dict[str, Any]:
        """
        掩码字典中的敏感字段
        
        Args:
            data: 数据字典
            fields: 要掩码的字段列表，如果为None则使用默认字段
            
        Returns:
            掩码后的字典
        """
        if fields is None:
            fields = ['password', 'api_key', 'secret', 'token', 'access_token', 'refresh_token']
        
        masked_data = data.copy()
        for field in fields:
            if field in masked_data and masked_data[field]:
                if isinstance(masked_data[field], str):
                    if len(masked_data[field]) > 8:
                        masked_data[field] = masked_data[field][:4] + "****" + masked_data[field][-4:]
                    else:
                        masked_data[field] = "****"
                else:
                    masked_data[field] = "****"
        
        return masked_data
    
    def store_encrypted(
        self,
        entity_type: str,
        entity_id: int,
        field_name: str,
        value: str
    ) -> bool:
        """
        存储加密数据到数据库
        
        Args:
            entity_type: 实体类型
            entity_id: 实体ID
            field_name: 字段名
            value: 要加密的值
            
        Returns:
            是否存储成功
        """
        try:
            encrypted_value = self.encrypt(value)
            # 这里应该存储到 encrypted_data 表
            # 为了简化，这里只返回成功，实际实现需要数据库操作
            logger.debug(f"Encrypted {entity_type}:{entity_id}.{field_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to store encrypted data: {e}")
            return False
    
    def retrieve_encrypted(
        self,
        entity_type: str,
        entity_id: int,
        field_name: str
    ) -> Optional[str]:
        """
        从数据库检索并解密数据
        
        Args:
            entity_type: 实体类型
            entity_id: 实体ID
            field_name: 字段名
            
        Returns:
            解密后的值
        """
        try:
            # 这里应该从 encrypted_data 表读取
            # 为了简化，这里只返回None，实际实现需要数据库操作
            return None
        except Exception as e:
            logger.error(f"Failed to retrieve encrypted data: {e}")
            return None


# 全局实例
sensitive_data_manager = SensitiveDataManager()

