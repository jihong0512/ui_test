# 4. AI驱动的测试用例生成

本部分深入讲解**测试用例生成智能体（Agent3）**，包括Few-shot学习、RAG检索、LLM代码生成的完整技术栈。

## 4.1 测试用例生成概览

### 为什么需要AI驱动？

**传统方式的问题**：
- ❌ 手动编写耗时（每个接口多个用例）
- ❌ 覆盖率难以保证（遗漏边界情况）
- ❌ 维护成本高（接口变化需手动更新）
- ❌ 测试数据难以构造（复杂业务逻辑）

**AI驱动的优势**：
- ✅ 自动生成，效率高（一键生成多个用例）
- ✅ 覆盖率高（AI能考虑边界和异常）
- ✅ 自动维护（接口变化自动重新生成）
- ✅ 智能数据生成（理解业务逻辑）

## 4.2 Few-shot学习

### 核心思想

```
与其告诉LLM规则，不如给它看"好作文"
```

**对比三种学习方式**：
```
0-shot：
  提示词：请为API生成测试用例
  结果：⭐ 很差，LLM很困惑
  
Few-shot：
  提示词：看这3个好例子，然后按这个风格生成
  结果：⭐⭐⭐⭐ 很好！
  
Few-shot + RAG：
  提示词：看好例子，也看你的项目历史用例
  结果：⭐⭐⭐⭐⭐ 完美！
```

### Few-shot提示词结构

```python
system_prompt = """
你是专业的API测试工程师。
为给定的API接口生成高质量的Pytest测试用例。
"""

few_shot_examples = """
【参考示例1：登录接口】
接口: POST /api/users/login
请求: {username: "test@example.com", password: "password123"}
响应: {code: 0, data: {token: "eyJ...", userId: 123}}

生成的测试代码:
def test_login_success():
    response = requests.post(
        f"{BASE_URL}/api/users/login",
        json={"username": "test@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["code"] == 0
    assert "token" in data["data"]
    assert "userId" in data["data"]

【参考示例2：需要认证的接口】
接口: GET /api/users/{userId}
需要: Authorization: Bearer {token}
响应: {code: 0, data: {id, name, email}}

生成的测试代码:
@pytest.fixture(scope="module")
def auth_token():
    response = requests.post(...)
    return response.json()["data"]["token"]

def test_get_user(auth_token):
    response = requests.get(
        f"{BASE_URL}/api/users/123",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert response.status_code == 200
    assert response.json()["code"] == 0
"""

user_prompt = f"""
根据上面的示例，为以下接口生成测试用例：
{interface_info}
"""
```

### 选择最相关的Few-shot例子

```python
def select_best_few_shot_examples(new_interface, example_pool, num_examples=3):
    """从示例池中选择最相关的例子"""
    
    best_examples = []
    
    # 优先级1：同样HTTP方法和相似URL
    for example in example_pool:
        if example['method'] == new_interface['method']:
            if similarity(example['url'], new_interface['url']) > 0.7:
                best_examples.append(example)
    
    if best_examples:
        return best_examples[:num_examples]
    
    # 优先级2：同样的认证需求
    for example in example_pool:
        if example.get('requires_auth') == new_interface.get('requires_auth'):
            best_examples.append(example)
    
    if best_examples:
        return best_examples[:num_examples]
    
    # 降级：返回任意示例
    return example_pool[:num_examples]
```

## 4.3 RAG检索增强

### 核心理念

```
不让LLM凭空生成，而是：
1. 先查找项目中相似的历史用例
2. 把这些用例作为参考给LLM
3. LLM基于这些参考生成新用例

好处：确保新用例继承项目最佳实践，风格一致
```

### RAG工作流

```
用户要求："生成订单支付接口的用例"
    ↓
向量检索 + BM25搜索
查找：项目中的支付、订单相关的历史用例
    ↓
结果：
  - 订单创建接口的用例
  - 其他支付接口的用例
  - 类似业务逻辑的用例
    ↓
LLM参考这些用例生成新用例
    ↓
高质量的新用例
```

### 向量化和存储

```python
from sentence_transformers import SentenceTransformer

class TestCaseVectorStore:
    """测试用例向量存储"""
    
    def __init__(self):
        # 使用轻量级但高质量的模型
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        self.vectors = {}
        self.metadata = {}
    
    def add_test_case(self, case_id: str, interface_info: dict, test_code: str):
        """添加测试用例到向量库"""
        
        # 构造文本（接口信息+测试代码片段）
        text = f"""
        接口: {interface_info['name']}
        方法: {interface_info['method']}
        路径: {interface_info['url']}
        测试代码: {test_code[:200]}
        """
        
        # 向量化
        vector = self.model.encode(text)
        
        # 存储
        self.vectors[case_id] = vector
        self.metadata[case_id] = {
            'interface_name': interface_info['name'],
            'test_code': test_code
        }
    
    def retrieve_similar_cases(self, query_interface: dict, top_k: int = 3):
        """检索相似的测试用例"""
        
        # 查询文本
        query_text = f"""
        接口: {query_interface['name']}
        方法: {query_interface['method']}
        路径: {query_interface['url']}
        """
        
        # 向量化查询
        query_vector = self.model.encode(query_text)
        
        # 计算相似度
        import numpy as np
        similarities = {}
        
        for case_id, vector in self.vectors.items():
            # 余弦相似度
            sim = np.dot(query_vector, vector) / (
                np.linalg.norm(query_vector) * np.linalg.norm(vector)
            )
            similarities[case_id] = sim
        
        # 返回top-k
        sorted_cases = sorted(similarities.items(), key=lambda x: x[1], reverse=True)
        
        results = []
        for case_id, score in sorted_cases[:top_k]:
            results.append({
                'score': score,
                'metadata': self.metadata[case_id]
            })
        
        return results
```

## 4.4 LLM代码生成

### 提示词构造

```python
def build_generation_prompt(interface_info, few_shot_examples, rag_context):
    """构造完整的用例生成提示词"""
    
    system_prompt = """
你是资深的API测试工程师，10年测试经验。
生成高质量的Python Pytest测试用例。

要求：
1. 代码必须可直接运行
2. 包括正常和异常场景
3. 充分的断言检查
4. 认证接口需要处理token
5. 依赖接口需要处理前置步骤
6. 代码简洁易读
"""
    
    few_shot_text = "【参考示例】\n" + "\n".join([
        f"示例{i}: {ex['name']}\n代码:\n{ex['code']}"
        for i, ex in enumerate(few_shot_examples, 1)
    ])
    
    rag_text = "【项目相似用例】\n" + "\n".join([
        f"参考{i}: {case['interface_name']} (相似度{case['score']:.1%})\n代码:\n{case['code'][:300]}"
        for i, case in enumerate(rag_context, 1)
    ])
    
    interface_text = f"""
【要生成的接口】
名称: {interface_info['name']}
方法: {interface_info['method']}
URL: {interface_info['url']}
请求参数: {interface_info.get('request_body', {})}
响应格式: {interface_info.get('response_schema', {})}
需要认证: {interface_info.get('requires_auth', False)}
依赖接口: {interface_info.get('dependencies', [])}
"""
    
    user_prompt = f"""
{few_shot_text}

{rag_text}

{interface_text}

请生成该接口的Pytest测试用例。只返回Python代码，不需要其他说明。
"""
    
    return system_prompt, user_prompt
```

### 调用LLM生成

```python
class TestCaseGenerator:
    """测试用例生成器"""
    
    def __init__(self, llm_service, vector_store):
        self.llm = llm_service
        self.vector_store = vector_store
    
    async def generate_test_case(self, interface_info: dict) -> str:
        """
        生成测试用例：Few-shot + RAG + LLM
        """
        
        # 步骤1：选择Few-shot示例
        few_shot = self._load_few_shot_examples()
        
        # 步骤2：RAG检索相似用例
        rag_context = self.vector_store.retrieve_similar_cases(interface_info)
        
        # 步骤3：构造提示词
        system_prompt, user_prompt = build_generation_prompt(
            interface_info,
            few_shot,
            rag_context
        )
        
        # 步骤4：调用LLM
        response = await self.llm.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,  # 低温度确保结构化输出
            max_tokens=2000
        )
        
        test_code = response['choices'][0]['message']['content']
        
        # 步骤5：存储到向量库（供后续RAG检索）
        self.vector_store.add_test_case(
            case_id=f"test_{interface_info['id']}",
            interface_info=interface_info,
            test_code=test_code
        )
        
        return test_code
```

## 4.5 测试数据生成

### 数据生成规则

```python
class TestDataGenerator:
    """测试数据生成器"""
    
    def generate_value(self, field_name: str, field_schema: dict):
        """根据字段定义生成测试数据"""
        
        field_type = field_schema.get('type', 'string')
        description = field_schema.get('description', '').lower()
        
        # 根据字段名和描述智能生成
        if 'email' in field_name or 'email' in description:
            return "test@example.com"
        elif 'password' in field_name or 'password' in description:
            return "TestPass@123"
        elif 'username' in field_name or 'username' in description:
            return "testuser"
        elif 'name' in field_name or 'name' in description:
            return "Test User"
        elif 'phone' in field_name or 'phone' in description:
            return "13800000000"
        elif 'url' in field_name or 'url' in description:
            return "http://example.com"
        elif field_type == 'integer':
            return 123
        elif field_type == 'number':
            return 123.45
        elif field_type == 'boolean':
            return True
        elif field_type == 'array':
            return []
        elif field_type == 'object':
            return {}
        else:
            return f"test_{field_name}"
```

## 4.6 最佳实践

### ✅ 推荐做法

1. **同时使用Few-shot和RAG**
   ```python
   # 推荐
   result = await generator.generate_with_few_shot_and_rag(interface)
   ```

2. **定期更新Few-shot示例**
   - 季度更新一次
   - 选择最新、最好的用例

3. **监控用例质量**
   - 跟踪用例是否通过
   - 收集低质量用例的反馈

### ⚠️ 避免的做法

1. ❌ 只用Few-shot不用RAG → 不够个性化
2. ❌ Few-shot示例过多（>5个）→ 提示词过长
3. ❌ 不清理RAG库中的低质量用例 →污染检索结果

---

## 4.7 智能断言生成

### 什么是智能断言？

智能断言是系统自动为测试用例生成验证规则，而不需要手动编写。它能够：

1. **自动推断验证字段**：根据接口定义识别需要验证的关键字段
2. **智能状态码判断**：根据HTTP方法自动推断期望的状态码
3. **支持复杂JSON提取**：从嵌套JSON响应中精确提取字段值
4. **多种断言类型**：相等、包含、大于/小于等多种判断方式
5. **LLM增强**：使用大模型理解业务语义生成更精准的断言

**对比**：
```
手动断言：
  ❌ 容易遗漏重要字段
  ❌ 状态码判断不准确
  ❌ 代码冗长且重复

智能断言：
  ✅ 自动覆盖关键字段
  ✅ 根据HTTP方法智能判断
  ✅ 代码简洁且可维护
```

### 断言自动生成规则

#### 1. 默认状态码断言（基于HTTP方法）

```python
def _generate_default_assertions(method: str) -> dict:
    """根据HTTP方法生成默认状态码断言"""
    
    status_map = {
        "GET": 200,           # 查询成功
        "POST": 201,          # 创建成功
        "PUT": 200,           # 更新成功
        "PATCH": 200,         # 部分更新成功
        "DELETE": 204         # 删除成功，无内容返回
    }
    
    return {
        "type": "status_code",
        "field": "status_code",
        "expected": status_map.get(method, 200),
        "description": f"{method}请求应该返回{status_map.get(method, 200)}"
    }
```

**为什么这样设计？**
- **GET**：查询操作，成功返回200 OK
- **POST**：创建操作，成功返回201 Created
- **PUT/PATCH**：更新操作，成功返回200 OK
- **DELETE**：删除操作，成功返回204 No Content（无返回体）

#### 2. 从响应Schema自动生成断言

```python
def generate_assertions_from_schema(
    api_interface: Dict[str, Any],
    response_schema: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """根据响应Schema生成断言规则"""
    
    assertions = []
    
    # 1. 状态码断言
    method = api_interface.get("method", "GET")
    assertions.append(_generate_default_assertions(method))
    
    # 2. 关键业务字段断言
    properties = response_schema.get("properties", {})
    required_fields = response_schema.get("required", [])
    
    # 业务状态码字段（通常是code、status等）
    if "code" in properties:
        assertions.append({
            "type": "equal",
            "field": "body.code",
            "expected": 0,
            "description": "业务状态码应该为0（成功）"
        })
    
    # 认证令牌字段（登录类接口必须返回）
    if "token" in str(properties).lower():
        assertions.append({
            "type": "json_body",
            "field": "body.data.token",
            "expected": "not_null",
            "description": "登录接口必须返回token"
        })
    
    # 必需字段非空验证
    for field in required_fields:
        if field in ["code", "token", "data"]:
            assertions.append({
                "type": "json_body",
                "field": f"body.{field}",
                "expected": "not_null",
                "description": f"字段{field}必须存在"
            })
    
    return assertions
```

#### 3. LLM智能生成断言

```python
async def generate_assertions_with_llm(
    self,
    api_interface: Dict[str, Any],
    response_schema: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """
    使用LLM根据接口定义生成智能断言规则
    """
    
    prompt = f"""
根据以下API接口定义，生成智能断言规则。
请理解接口的业务含义，生成关键的验证断言。

接口信息：
- 名称：{api_interface.get('name')}
- 方法：{api_interface.get('method')}
- 描述：{api_interface.get('description')}

响应Schema：
{json.dumps(response_schema, ensure_ascii=False, indent=2)}

请生成JSON格式的断言规则，关注以下几点：
1. 业务状态码（通常是code字段，0表示成功）
2. 关键数据字段（token、id、userId等）
3. 数据类型验证（确保字段类型正确）
4. 业务逻辑验证（如时间戳应该大于0）

返回格式：
[
  {{
    "type": "equal",
    "field": "body.code",
    "expected": 0,
    "description": "业务状态码应该为0"
  }},
  {{
    "type": "json_body",
    "field": "body.data.token",
    "expected": "not_null",
    "description": "必须返回token"
  }}
]
"""
    
    result = await self.llm_service.chat(
        prompt,
        temperature=0.3  # 低随机性，确保输出稳定
    )
    
    return json.loads(result)
```

### 断言类型详解

```python
# 断言类型支持表
assertion_types = {
    "status_code": {
        "说明": "HTTP状态码断言",
        "例子": {"field": "status_code", "expected": 200}
    },
    "equal": {
        "说明": "相等性断言",
        "例子": {"field": "body.code", "expected": 0}
    },
    "not_equal": {
        "说明": "不相等断言",
        "例子": {"field": "body.code", "expected": -1}
    },
    "contains": {
        "说明": "包含断言",
        "例子": {"field": "body.message", "expected": "success"}
    },
    "greater_than": {
        "说明": "大于断言",
        "例子": {"field": "body.data.expiresIn", "expected": 0}
    },
    "less_than": {
        "说明": "小于断言",
        "例子": {"field": "body.data.age", "expected": 150}
    },
    "json_body": {
        "说明": "JSON字段存在性断言",
        "例子": {"field": "body.data.token", "expected": "not_null"}
    },
    "json_type": {
        "说明": "JSON字段类型断言",
        "例子": {"field": "body.data.id", "expected": "integer"}
    }
}
```

### 完整的断言生成示例

```python
# 接口定义示例
api_interface = {
    "name": "用户登录",
    "method": "POST",
    "description": "使用用户名和密码登录",
    "response_schema": {
        "type": "object",
        "properties": {
            "code": {"type": "integer", "description": "状态码"},
            "message": {"type": "string", "description": "返回信息"},
            "data": {
                "type": "object",
                "properties": {
                    "token": {"type": "string"},
                    "userId": {"type": "integer"},
                    "expiresIn": {"type": "integer"}
                }
            }
        },
        "required": ["code", "data"]
    }
}

# 自动生成的断言规则
generated_assertions = [
    {
        "type": "status_code",
        "field": "status_code",
        "expected": 201,
        "description": "POST请求应该返回201"
    },
    {
        "type": "equal",
        "field": "body.code",
        "expected": 0,
        "description": "业务状态码应该为0（成功）"
    },
    {
        "type": "json_body",
        "field": "body.data.token",
        "expected": "not_null",
        "description": "登录接口必须返回token"
    },
    {
        "type": "json_body",
        "field": "body.data.userId",
        "expected": "not_null",
        "description": "登录接口必须返回userId"
    },
    {
        "type": "greater_than",
        "field": "body.data.expiresIn",
        "expected": 0,
        "description": "token有效期应该大于0"
    }
]
```

### 断言与测试用例代码的关系

生成的断言会被集成到pytest测试用例中：

```python
import pytest
import requests

class TestUserLogin:
    """用户登录测试"""
    
    def test_login_success(self):
        """测试正常登录"""
        
        # 发送请求
        response = requests.post(
            "https://api.example.com/api/login",
            json={"username": "test", "password": "pass123"}
        )
        
        # 执行自动生成的断言
        # 1. 状态码断言
        assert response.status_code == 201, \
            f"期望状态码201，实际{response.status_code}"
        
        # 2. 业务状态码断言
        data = response.json()
        assert data["code"] == 0, \
            f"业务状态码应该为0，实际{data['code']}"
        
        # 3. token存在性断言
        assert "token" in data["data"], \
            "登录接口必须返回token"
        
        # 4. userId存在性断言
        assert data["data"]["userId"] is not None, \
            "登录接口必须返回userId"
        
        # 5. 有效期有效性断言
        assert data["data"]["expiresIn"] > 0, \
            f"token有效期应该大于0，实际{data['data']['expiresIn']}"
```

### 最佳实践

✅ **推荐做法**：
1. 为每个接口自动生成默认断言（状态码）
2. 为关键业务字段添加断言（code、token、id等）
3. 添加字段类型验证
4. 使用LLM进行语义理解，生成更智能的规则
5. 为每个断言添加清晰的描述

❌ **避免的做法**：
1. 只断言状态码，不验证响应内容
2. 硬编码字段值（应该用"not_null"等检查存在性）
3. 忽略嵌套JSON的提取
4. 不处理异常响应格式

---

## 4.8 结构化测试用例生成

### 什么是结构化用例？

结构化用例是指遵循统一格式和规范的测试用例，包含：

1. **标准元数据**：用例ID、名称、优先级、标签等
2. **完整的输入**：请求参数、请求头、请求体等
3. **预期输出**：状态码、响应字段、断言规则等
4. **执行信息**：前置条件、依赖关系、执行顺序等
5. **业务场景**：用例涉及的业务流程、测试目的等

**结构化的好处**：
- 📊 易于分类和管理（按模块、优先级、场景等）
- 🔄 支持自动化执行（规范化的格式）
- 📈 便于质量分析（覆盖率、成功率等）
- 🔗 支持链式执行（前置条件、数据流转）

### 结构化用例数据模型

```python
from typing import List, Dict, Any, Optional
from enum import Enum
from pydantic import BaseModel
from datetime import datetime

class CaseStatus(str, Enum):
    """用例状态"""
    ACTIVE = "active"  # 激活
    BLOCKED = "blocked"  # 阻塞（存在缺陷）
    DEPRECATED = "deprecated"  # 弃用

class CasePriority(str, Enum):
    """用例优先级"""
    P0 = "p0"  # 最高优先级（核心功能）
    P1 = "p1"  # 高优先级（重要功能）
    P2 = "p2"  # 中优先级（一般功能）
    P3 = "p3"  # 低优先级（边界情况）

class TestCase(BaseModel):
    """结构化测试用例"""
    
    # 基础信息
    id: str  # 用例唯一ID
    name: str  # 用例名称
    description: str  # 用例描述
    status: CaseStatus = CaseStatus.ACTIVE  # 用例状态
    priority: CasePriority = CasePriority.P2  # 优先级
    
    # 接口信息
    api_id: str  # 关联的API ID
    api_method: str  # HTTP方法
    api_url: str  # API路径
    
    # 测试数据
    request_headers: Dict[str, Any] = {}  # 请求头
    request_params: Dict[str, Any] = {}  # 查询参数
    request_body: Optional[Dict[str, Any]] = None  # 请求体
    
    # 预期结果
    expected_status_code: int  # 期望状态码
    expected_response: Optional[Dict[str, Any]] = None  # 期望响应
    assertions: List[Dict[str, Any]] = []  # 断言规则列表
    
    # 业务信息
    business_scenario: str  # 业务场景（如"用户登录"）
    test_type: str  # 用例类型（如"正常场景"、"异常场景"）
    tags: List[str] = []  # 标签（用于分类）
    
    # 依赖关系
    dependencies: List[str] = []  # 依赖的其他用例ID
    setup_steps: List[str] = []  # 前置步骤
    teardown_steps: List[str] = []  # 后置步骤
    
    # 数据提取配置（用于链式执行）
    extract_fields: Dict[str, str] = {}  # 从响应中提取字段
    # 例如：{"token": "data.token", "user_id": "data.user.id"}
    
    # 元数据
    created_by: str  # 创建者
    created_at: datetime  # 创建时间
    updated_at: datetime  # 更新时间
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "TC001",
                "name": "测试用户登录成功",
                "description": "使用正确的用户名和密码进行登录",
                "api_method": "POST",
                "api_url": "/api/users/login",
                "request_body": {
                    "username": "test@example.com",
                    "password": "password123"
                },
                "expected_status_code": 200,
                "assertions": [
                    {
                        "type": "equal",
                        "field": "data.code",
                        "expected": 0
                    },
                    {
                        "type": "json_body",
                        "field": "data.token",
                        "expected": "not_null"
                    }
                ],
                "business_scenario": "用户登录",
                "test_type": "正常场景",
                "tags": ["auth", "login", "happy_path"],
                "dependencies": [],
                "extract_fields": {
                    "token": "data.token",
                    "user_id": "data.userId"
                }
            }
        }
```

### 生成结构化用例

```python
class StructuredCaseGenerator:
    """结构化用例生成器"""
    
    def __init__(self):
        self.llm_service = LLMService()
        self.rag_service = HybridRAGService()
    
    async def generate_test_cases(
        self,
        api_info: Dict[str, Any],
        project_id: int,
        num_cases: int = 5,
        include_edge_cases: bool = True
    ) -> List[TestCase]:
        """为单个API生成多个结构化测试用例"""
        
        # 1️⃣ 使用RAG检索相关的测试用例示例
        rag_results = await self.rag_service.hybrid_search(
            f"{api_info['name']} {api_info.get('description', '')}",
            project_id,
            top_k=5
        )
        
        # 2️⃣ 生成用例框架
        test_cases = []
        
        # 正常场景用例
        normal_cases = await self._generate_normal_cases(
            api_info, rag_results, project_id
        )
        test_cases.extend(normal_cases)
        
        # 边界场景用例
        if include_edge_cases:
            edge_cases = await self._generate_edge_cases(
                api_info, rag_results, project_id
            )
            test_cases.extend(edge_cases)
        
        # 异常场景用例
        error_cases = await self._generate_error_cases(
            api_info, rag_results, project_id
        )
        test_cases.extend(error_cases)
        
        # 3️⃣ 为每个用例分配优先级和ID
        for idx, case in enumerate(test_cases):
            case.id = f"TC_{api_info.get('id', 'API')}_{idx:03d}"
            case.api_id = api_info.get('id', '')
            case.api_method = api_info.get('method', 'GET')
            case.api_url = api_info.get('url', '')
            
            # 分配优先级：正常场景P0，边界P1，异常P2
            if case.test_type == "正常场景":
                case.priority = CasePriority.P0
            elif case.test_type == "边界场景":
                case.priority = CasePriority.P1
            else:
                case.priority = CasePriority.P2
        
        return test_cases
    
    async def _generate_normal_cases(
        self,
        api_info: Dict,
        rag_results: List[Dict],
        project_id: int
    ) -> List[TestCase]:
        """生成正常场景用例"""
        
        prompt = f"""
请为以下API生成3个正常场景的测试用例。

API信息：
- 名称：{api_info.get('name', '')}
- 方法：{api_info.get('method', 'GET')}
- URL：{api_info.get('url', '')}
- 描述：{api_info.get('description', '')}
- 参数定义：{json.dumps(api_info.get('parameters', {}), ensure_ascii=False)}

参考的相似用例：
{json.dumps([r.get('text', '') for r in rag_results[:3]], ensure_ascii=False)}

请以JSON格式生成，每个用例包含：
1. name（用例名称）
2. request_body（请求体，使用真实的有效数据）
3. request_params（查询参数）
4. expected_status_code（期望状态码）
5. expected_response（期望响应结构）
6. assertions（断言列表）
7. tags（标签）
8. extract_fields（需要提取的字段）

返回格式：
{{
    "cases": [
        {{
            "name": "...",
            "request_body": {{}},
            ...
        }}
    ]
}}
"""
        
        response = await self.llm_service.chat(prompt)
        
        try:
            data = json.loads(response)
            cases = []
            
            for case_data in data.get('cases', []):
                test_case = TestCase(
                    name=case_data.get('name', 'Normal Case'),
                    description=f"正常场景：{case_data.get('name', '')}",
                    test_type="正常场景",
                    business_scenario=api_info.get('name', ''),
                    request_body=case_data.get('request_body', {}),
                    request_params=case_data.get('request_params', {}),
                    expected_status_code=case_data.get('expected_status_code', 200),
                    expected_response=case_data.get('expected_response'),
                    assertions=case_data.get('assertions', []),
                    tags=case_data.get('tags', []),
                    extract_fields=case_data.get('extract_fields', {}),
                    created_by="AI_Agent",
                    created_at=datetime.now(),
                    updated_at=datetime.now()
                )
                cases.append(test_case)
            
            return cases
        except:
            return []
    
    async def _generate_edge_cases(
        self,
        api_info: Dict,
        rag_results: List[Dict],
        project_id: int
    ) -> List[TestCase]:
        """生成边界场景用例"""
        
        prompt = f"""
请为以下API生成2个边界场景的测试用例（如空值、极大值、极小值等）。

API信息：
- 名称：{api_info.get('name', '')}
- 参数：{json.dumps(api_info.get('parameters', {}), ensure_ascii=False)}

请返回JSON格式，包含name、request_body、expected_status_code、assertions等字段。
"""
        
        response = await self.llm_service.chat(prompt)
        
        try:
            data = json.loads(response)
            cases = []
            
            for case_data in data.get('cases', []):
                test_case = TestCase(
                    name=case_data.get('name', 'Edge Case'),
                    description=f"边界场景：{case_data.get('name', '')}",
                    test_type="边界场景",
                    business_scenario=api_info.get('name', ''),
                    request_body=case_data.get('request_body', {}),
                    expected_status_code=case_data.get('expected_status_code', 400),
                    assertions=case_data.get('assertions', []),
                    tags=['edge_case'],
                    created_by="AI_Agent",
                    created_at=datetime.now(),
                    updated_at=datetime.now()
                )
                cases.append(test_case)
            
            return cases
        except:
            return []
    
    async def _generate_error_cases(
        self,
        api_info: Dict,
        rag_results: List[Dict],
        project_id: int
    ) -> List[TestCase]:
        """生成异常场景用例"""
        
        # 异常场景：缺少必填参数、格式错误、无权限等
        common_errors = [
            ("缺少必填参数", 400, "必填参数不能为空"),
            ("无效的请求格式", 400, "请求格式错误"),
            ("未授权", 401, "请求未经授权"),
            ("禁止访问", 403, "无权访问此资源"),
            ("服务器错误", 500, "服务器内部错误")
        ]
        
        cases = []
        
        for error_name, status_code, desc in common_errors[:2]:
            test_case = TestCase(
                name=f"测试{error_name}",
                description=desc,
                test_type="异常场景",
                business_scenario=api_info.get('name', ''),
                request_body={"invalid_field": "xxx"},
                expected_status_code=status_code,
                assertions=[
                    {
                        "type": "status_code",
                        "expected": status_code
                    }
                ],
                tags=['error_case', error_name],
                created_by="AI_Agent",
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            cases.append(test_case)
        
        return cases
```

### 用例场景组织

```python
class TestScenario(BaseModel):
    """测试场景（用例组）"""
    id: str
    name: str
    description: str
    test_cases: List[TestCase] = []  # 该场景下的所有用例
    
    # 执行链配置
    execution_order: List[str] = []  # 用例执行顺序（按ID）
    parallel_groups: List[List[str]] = []  # 可并行执行的用例组

class ScenarioBuilder:
    """测试场景构建器"""
    
    async def build_scenario(
        self,
        scenario_name: str,
        apis: List[Dict[str, Any]],
        project_id: int
    ) -> TestScenario:
        """为业务场景构建完整的测试用例集"""
        
        scenario = TestScenario(
            id=f"SCENARIO_{int(time.time())}",
            name=scenario_name,
            description=f"业务场景：{scenario_name}"
        )
        
        # 1️⃣ 为每个API生成用例
        all_test_cases = []
        for api_info in apis:
            cases = await self.case_generator.generate_test_cases(
                api_info, project_id, num_cases=3
            )
            all_test_cases.extend(cases)
        
        # 2️⃣ 分析用例间的依赖关系
        dependencies = self._analyze_dependencies(all_test_cases)
        
        # 3️⃣ 进行拓扑排序，确定执行顺序
        execution_order = self._topological_sort(
            all_test_cases,
            dependencies
        )
        
        # 4️⃣ 识别可并行执行的用例
        parallel_groups = self._identify_parallel_groups(
            execution_order,
            dependencies
        )
        
        scenario.test_cases = all_test_cases
        scenario.execution_order = execution_order
        scenario.parallel_groups = parallel_groups
        
        return scenario
    
    def _analyze_dependencies(
        self,
        test_cases: List[TestCase]
    ) -> Dict[str, List[str]]:
        """分析用例间的依赖关系"""
        dependencies = {}
        
        for case in test_cases:
            # 根据接口的输入输出分析依赖
            # 如果某个用例的输入参数在另一个用例的输出中，则存在依赖
            
            dependent_cases = []
            for other_case in test_cases:
                if case.id != other_case.id:
                    # 检查other_case的提取字段是否在case的输入中
                    for extract_key in other_case.extract_fields.keys():
                        if extract_key in str(case.request_body):
                            dependent_cases.append(other_case.id)
                            break
            
            dependencies[case.id] = dependent_cases
        
        return dependencies
    
    def _topological_sort(
        self,
        test_cases: List[TestCase],
        dependencies: Dict[str, List[str]]
    ) -> List[str]:
        """拓扑排序确定执行顺序"""
        from collections import deque
        
        # 计算入度
        in_degree = {case.id: 0 for case in test_cases}
        for case_id, deps in dependencies.items():
            in_degree[case_id] = len(deps)
        
        # BFS拓扑排序
        queue = deque([case.id for case in test_cases if in_degree[case.id] == 0])
        sorted_order = []
        
        while queue:
            case_id = queue.popleft()
            sorted_order.append(case_id)
            
            # 找到所有依赖此用例的用例
            for other_id, deps in dependencies.items():
                if case_id in deps:
                    in_degree[other_id] -= 1
                    if in_degree[other_id] == 0:
                        queue.append(other_id)
        
        return sorted_order
    
    def _identify_parallel_groups(
        self,
        execution_order: List[str],
        dependencies: Dict[str, List[str]]
    ) -> List[List[str]]:
        """识别可并行执行的用例组"""
        parallel_groups = []
        
        i = 0
        while i < len(execution_order):
            # 找到当前层级可并行执行的所有用例
            current_group = [execution_order[i]]
            i += 1
            
            while i < len(execution_order):
                # 检查是否与当前组有依赖关系
                can_parallel = True
                for case_id in current_group:
                    if dependencies.get(execution_order[i]) and case_id in dependencies.get(execution_order[i], []):
                        can_parallel = False
                        break
                
                if can_parallel:
                    current_group.append(execution_order[i])
                    i += 1
                else:
                    break
            
            if len(current_group) > 0:
                parallel_groups.append(current_group)
        
        return parallel_groups
```

### 最佳实践

✅ **推荐做法**：
1. 为每个API生成3类用例（正常、边界、异常）
2. 使用结构化模型便于存储和查询
3. 在用例中记录依赖关系支持链式执行
4. 设置合理的优先级便于用例选取
5. 使用标签分类便于管理

❌ **避免的做法**：
1. 生成过多重复的用例（应该去重）
2. 忽视异常场景（只测试happy path）
3. 不记录用例的依赖关系（难以链式执行）
4. 用例数据硬编码（应该参数化）
5. 不追踪用例的维护者和修改历史

---

**本部分总结**：
- ✓ 理解结构化用例的定义和优势
- ✓ 掌握用例数据模型的设计
- ✓ 能够自动生成正常、边界、异常三类用例
- ✓ 知道如何组织用例成场景
- ✓ 学会分析用例间的依赖关系和执行顺序

下一部分将讲解测试执行引擎：如何按正确顺序执行用例并自动传递数据。

