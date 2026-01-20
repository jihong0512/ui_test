# 3. 接口依赖分析与Neo4j图数据库

本部分深入讲解**依赖分析智能体（Agent2）**的实现，包括依赖类型识别、Neo4j存储与查询、拓扑排序算法。

## 3.1 依赖分析的四个维度

### 参数依赖
某接口的请求参数来自另一接口的响应
```
登录接口 response: {token, userId}
          ↓
创建订单接口 需要: token (在header中) 和 userId (在body中)
```

### 业务流依赖
接口的业务顺序依赖（CRUD顺序）
```
创建 (POST) → 读取 (GET) → 更新 (PUT) → 删除 (DELETE)
```

### 资源依赖
某接口依赖特定资源的存在
```
"获取订单详情" 依赖 "创建订单"
```

### 认证依赖
某接口需要先认证（获得token）
```
需要 Authorization header 的接口
  都依赖于 "登录" 或其他认证接口
```

## 3.2 依赖识别方法

### 规则分析（快速）
```python
def analyze_parameter_dependencies(interfaces: List[Dict]) -> List[Dict]:
    """识别参数依赖"""
    dependencies = []
    
    for source_api in interfaces:
        source_response = source_api.get('response_body', {})
        response_fields = extract_fields(source_response)
        
        for target_api in interfaces:
            if source_api == target_api:
                continue
            
            target_request = target_api.get('request_body', {})
            request_fields = extract_fields(target_request)
            
            # 检查是否有字段匹配
            matched_fields = set(response_fields) & set(request_fields)
            
            if matched_fields:
                dependencies.append({
                    'source_id': source_api['id'],
                    'target_id': target_api['id'],
                    'type': 'parameter',
                    'fields': list(matched_fields),
                    'confidence': 0.9  # 规则分析较为可靠
                })
    
    return dependencies

def analyze_crud_dependencies(interfaces: List[Dict]) -> List[Dict]:
    """识别CRUD顺序依赖"""
    dependencies = []
    
    # 按URL分组
    url_groups = {}
    for api in interfaces:
        url = api['url'].split('{')[0]  # 去掉参数部分
        if url not in url_groups:
            url_groups[url] = []
        url_groups[url].append(api)
    
    # 对每个URL组，建立CRUD顺序
    for url, apis in url_groups.items():
        crud_order = {'POST': 0, 'GET': 1, 'PUT': 2, 'DELETE': 3}
        sorted_apis = sorted(apis, key=lambda x: crud_order.get(x['method'], 999))
        
        for i in range(len(sorted_apis) - 1):
            source = sorted_apis[i]
            target = sorted_apis[i + 1]
            dependencies.append({
                'source_id': target['id'],
                'target_id': source['id'],
                'type': 'crud',
                'fields': [],
                'confidence': 0.8
            })
    
    return dependencies
```

### LLM辅助分析（精准）
```python
async def analyze_with_llm(interfaces: str, llm_service) -> List[Dict]:
    """使用LLM识别隐含的依赖关系"""
    
    prompt = f"""
    分析以下API接口的依赖关系。
    
    接口列表：
    {interfaces}
    
    请识别：
    1. 参数依赖：某接口需要使用另一接口的响应数据
    2. 业务依赖：接口的业务逻辑顺序关系
    3. 认证依赖：需要token或认证的接口
    
    返回格式：JSON数组，每个元素包含 source_id, target_id, type, reason
    """
    
    result = await llm_service.chat(prompt, temperature=0.3)
    dependencies = parse_json(result)
    
    return dependencies
```

## 3.3 Neo4j图数据库

### 为什么用Neo4j？

| 操作 | MySQL | Neo4j | 
|------|-------|-------|
| 查询直接依赖 | SELECT依赖 | MATCH()关系 |
| 查询多跳依赖 | 需要递归JOIN | 一行Cypher |
| 查询依赖链 | 极其复杂 | MATCH path 简单 |
| 检测循环 | 需要特殊算法 | 图分析原生支持 |

### Neo4j核心概念

#### 节点（Node）：代表接口
```
(api:APIInterface {
  id: "login_001",
  name: "用户登录",
  method: "POST",
  url: "/api/login",
  project_id: 123
})
```

#### 关系（Relationship）：代表依赖
```
(创建订单)-[DEPENDS_ON {
  type: "parameter",
  fields: ["token", "userId"],
  confidence: 0.95
}]->(登录)
```

### 存储到Neo4j

```python
from neo4j import GraphDatabase
from typing import List, Dict

class Neo4jStore:
    def __init__(self, uri, username, password):
        self.driver = GraphDatabase.driver(uri, auth=(username, password))
    
    def store_interfaces_and_dependencies(self, interfaces: List[Dict], dependencies: List[Dict], project_id: int):
        """存储接口和依赖关系到Neo4j"""
        
        with self.driver.session() as session:
            # 步骤1：创建接口节点
            for interface in interfaces:
                session.run("""
                    MERGE (api:APIInterface {
                        id: $id,
                        project_id: $project_id
                    })
                    SET api.name = $name,
                        api.method = $method,
                        api.url = $url,
                        api.description = $description,
                        api.requires_auth = $requires_auth
                """, {
                    "id": interface["id"],
                    "project_id": project_id,
                    "name": interface["name"],
                    "method": interface["method"],
                    "url": interface["url"],
                    "description": interface.get("description", ""),
                    "requires_auth": interface.get("requires_auth", False)
                })
            
            # 步骤2：创建依赖关系
            for dep in dependencies:
                session.run("""
                    MATCH (source:APIInterface {id: $source_id})
                    MATCH (target:APIInterface {id: $target_id})
                    MERGE (source)-[r:DEPENDS_ON]->(target)
                    SET r.type = $type,
                        r.fields = $fields,
                        r.confidence = $confidence
                """, {
                    "source_id": dep["source_id"],
                    "target_id": dep["target_id"],
                    "type": dep.get("type", "parameter"),
                    "fields": dep.get("fields", []),
                    "confidence": dep.get("confidence", 0.9)
                })
    
    def get_all_dependencies(self, project_id: int) -> List[Dict]:
        """
        查询项目的所有依赖关系
        
        返回: 所有的源→目标依赖对
        """
        with self.driver.session() as session:
            result = session.run("""
                MATCH (source:APIInterface)-[r:DEPENDS_ON]->(target:APIInterface)
                WHERE source.project_id = $project_id
                RETURN {
                    source_id: source.id,
                    source_name: source.name,
                    target_id: target.id,
                    target_name: target.name,
                    type: r.type,
                    fields: r.fields
                } as dependency
            """, {"project_id": project_id})
            
            return [record["dependency"] for record in result]
    
    def get_dependency_chain(self, target_api_id: str, project_id: int) -> List[Dict]:
        """
        查询某个接口的完整依赖链（多跳）
        
        例: 查询"查询订单"接口的所有前置接口
        """
        with self.driver.session() as session:
            result = session.run("""
                MATCH path = (target:APIInterface {id: $target_id})
                          <-[:DEPENDS_ON*]-(ancestor:APIInterface)
                WHERE target.project_id = $project_id
                RETURN {
                    api_id: ancestor.id,
                    api_name: ancestor.name,
                    api_method: ancestor.method,
                    api_url: ancestor.url
                } as ancestor
                ORDER BY length(path)
            """, {
                "target_id": target_api_id,
                "project_id": project_id
            })
            
            return [record["ancestor"] for record in result]
    
    def detect_circular_dependencies(self, project_id: int) -> List[str]:
        """检测循环依赖"""
        with self.driver.session() as session:
            result = session.run("""
                MATCH (a:APIInterface)-[:DEPENDS_ON*]->(b:APIInterface)-[:DEPENDS_ON*]->(a)
                WHERE a.project_id = $project_id
                RETURN DISTINCT a.name as circular_api
            """, {"project_id": project_id})
            
            return [record["circular_api"] for record in result]
    
    def get_critical_interfaces(self, project_id: int, limit: int = 10) -> List[Dict]:
        """
        找出关键接口（被最多接口依赖）
        """
        with self.driver.session() as session:
            result = session.run("""
                MATCH (critical:APIInterface {project_id: $project_id})<-[:DEPENDS_ON]-(dependent)
                WITH critical, count(distinct dependent) as dependency_count
                RETURN {
                    interface_id: critical.id,
                    interface_name: critical.name,
                    dependency_count: dependency_count
                } as interface_info
                ORDER BY dependency_count DESC
                LIMIT $limit
            """, {"project_id": project_id, "limit": limit})
            
            return [record["interface_info"] for record in result]
    
    def close(self):
        """关闭Neo4j连接"""
        self.driver.close()
```

**使用示例**：
```python
# 初始化
store = Neo4jStore(
    uri="bolt://localhost:7687",
    username="neo4j",
    password="password"
)

# 准备数据
interfaces = [
    {
        "id": "login_001",
        "name": "用户登录",
        "method": "POST",
        "url": "/api/login",
        "description": "使用用户名密码登录",
        "requires_auth": False
    },
    {
        "id": "order_001",
        "name": "创建订单",
        "method": "POST",
        "url": "/api/order",
        "description": "创建新订单，需要token和userId",
        "requires_auth": True
    },
    {
        "id": "order_002",
        "name": "查询订单",
        "method": "GET",
        "url": "/api/order/{orderId}",
        "description": "查询订单详情",
        "requires_auth": True
    }
]

dependencies = [
    {
        "source_id": "order_001",
        "target_id": "login_001",
        "type": "parameter",
        "fields": ["token", "userId"],
        "confidence": 0.95
    },
    {
        "source_id": "order_002",
        "target_id": "order_001",
        "type": "parameter",
        "fields": ["orderId"],
        "confidence": 0.98
    }
]

# 存储到Neo4j
print("存储接口和依赖关系到Neo4j...")
store.store_interfaces_and_dependencies(interfaces, dependencies, project_id=123)

# 查询所有依赖
print("\n查询所有依赖关系:")
all_deps = store.get_all_dependencies(project_id=123)
for dep in all_deps:
    print(f"  {dep['source_name']} → {dep['target_name']} (字段: {dep['fields']})")

# 查询依赖链
print("\n查询'查询订单'接口的完整依赖链:")
chain = store.get_dependency_chain("order_002", project_id=123)
for ancestor in chain:
    print(f"  - {ancestor['api_name']} ({ancestor['api_method']} {ancestor['api_url']})")

# 检测循环依赖
circular = store.detect_circular_dependencies(project_id=123)
if circular:
    print(f"\n❌ 检测到循环依赖: {circular}")
else:
    print("\n✅ 无循环依赖")

# 找出关键接口
print("\n关键接口（被依赖最多）:")
critical = store.get_critical_interfaces(project_id=123, limit=5)
for info in critical:
    print(f"  {info['interface_name']} - 被{info['dependency_count']}个接口依赖")

store.close()
```
```

### Neo4j查询示例

```cypher
-- 查询接口的直接依赖
MATCH (target:APIInterface {id: 'order_001'})
      -[:DEPENDS_ON]
      ->(source:APIInterface)
RETURN source.name, source.method, source.url

-- 查询接口的所有间接依赖（多跳）
MATCH (target:APIInterface {id: 'order_002'})
      <-[:DEPENDS_ON*]-(source:APIInterface)
RETURN DISTINCT source.name
ORDER BY length(path)

-- 查询依赖链（从A到B的完整路径）
MATCH path = (source:APIInterface {id: 'api_1'})
            -[:DEPENDS_ON*]
            ->(target:APIInterface {id: 'api_5'})
RETURN path, length(path) as steps

-- 检测循环依赖
MATCH (a:APIInterface)
     -[:DEPENDS_ON*]
     ->(b:APIInterface)
     -[:DEPENDS_ON*]
     ->(a)
RETURN DISTINCT a.name as circular_api

-- 找出关键接口（被最多接口依赖）
MATCH (critical:APIInterface)<-[:DEPENDS_ON]-(dependent)
WITH critical, count(dependent) as dependency_count
RETURN critical.name, dependency_count
ORDER BY dependency_count DESC
LIMIT 10
```

## 3.4 拓扑排序算法

### Kahn算法原理

```
目标：将有向无环图转换为线性执行顺序

算法步骤：
1. 计算每个节点的入度（有多少个依赖它的节点）
2. 将入度为0的节点加入队列
3. 循环：
   - 从队列取出一个节点，加入结果
   - 删除该节点的出边
   - 更新受影响节点的入度
   - 入度变为0的节点加入队列
4. 如果结果节点数 < 总节点数，说明有循环依赖
```

### Python实现

```python
from collections import defaultdict, deque

class TopologicalSorter:
    """Kahn算法的拓扑排序实现"""
    
    def __init__(self):
        self.graph = defaultdict(list)  # 接口ID → 它依赖的接口
        self.in_degree = defaultdict(int)
    
    def add_edge(self, source_id, target_id):
        """添加边：source依赖于target"""
        self.graph[target_id].append(source_id)
        self.in_degree[source_id] += 1
    
    def sort(self, all_ids: list) -> tuple:
        """
        执行拓扑排序
        
        返回：(排序结果, 是否有循环)
        """
        # 初始化入度
        in_degree = defaultdict(int)
        for api_id in all_ids:
            if api_id not in in_degree:
                in_degree[api_id] = 0
        
        for api_id in all_ids:
            for dependent in self.graph[api_id]:
                in_degree[dependent] += 1
        
        # 初始化队列
        queue = deque([api_id for api_id in all_ids if in_degree[api_id] == 0])
        result = []
        
        # Kahn算法的核心循环
        while queue:
            current = queue.popleft()
            result.append(current)
            
            for dependent in self.graph[current]:
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)
        
        # 检查循环依赖
        has_cycle = len(result) != len(all_ids)
        return result, has_cycle
```

### 完整例子

```python
# 创建排序器
sorter = TopologicalSorter()

# 电商API的依赖关系
apis = ["login", "getProduct", "addCart", "viewCart", "createOrder", "payOrder"]

# 添加依赖
sorter.add_edge("getProduct", "login")      # getProduct需要登录
sorter.add_edge("addCart", "login")         # addCart需要登录
sorter.add_edge("addCart", "getProduct")    # addCart需要先看商品
sorter.add_edge("viewCart", "addCart")      # viewCart需要先添加
sorter.add_edge("createOrder", "viewCart")  # 创建订单需要查看购物车
sorter.add_edge("payOrder", "createOrder")  # 支付需要先创建

# 执行排序
sorted_ids, has_cycle = sorter.sort(apis)

if has_cycle:
    print("❌ 有循环依赖")
else:
    print("✅ 执行顺序:", sorted_ids)
    # 输出: ['login', 'getProduct', 'addCart', 'viewCart', 'createOrder', 'payOrder']
```

## 3.5 完整的依赖分析实现

```python
class DependencyAnalyzer:
    """完整的依赖分析器"""
    
    def __init__(self, neo4j_service, llm_service):
        self.neo4j = neo4j_service
        self.llm = llm_service
    
    async def analyze_and_store(
        self,
        interfaces: List[Dict],
        project_id: int,
        use_llm: bool = True
    ) -> dict:
        """
        分析依赖关系并存储到Neo4j
        """
        
        # 步骤1：规则分析
        dependencies = []
        dependencies.extend(self._analyze_parameter_dependencies(interfaces))
        dependencies.extend(self._analyze_crud_dependencies(interfaces))
        dependencies.extend(self._analyze_auth_dependencies(interfaces))
        
        # 步骤2：LLM补充（可选）
        if use_llm:
            llm_deps = await self._analyze_with_llm(interfaces)
            # 合并LLM结果（去重）
            dependencies.extend(llm_deps)
            dependencies = self._deduplicate_dependencies(dependencies)
        
        # 步骤3：存储到Neo4j
        self.neo4j.store_interfaces_and_dependencies(
            interfaces,
            dependencies,
            project_id
        )
        
        # 步骤4：检查循环依赖
        sorter = TopologicalSorter()
        for dep in dependencies:
            sorter.add_edge(dep['source_id'], dep['target_id'])
        
        sorted_ids, has_cycle = sorter.sort([i['id'] for i in interfaces])
        
        if has_cycle:
            raise ValueError("❌ 检测到循环依赖，请检查API设计")
        
        return {
            'total_interfaces': len(interfaces),
            'total_dependencies': len(dependencies),
            'execution_order': sorted_ids,
            'project_id': project_id
        }
    
    def _analyze_parameter_dependencies(self, interfaces: List[Dict]) -> List[Dict]:
        """识别参数依赖"""
        # ... 实现代码
        pass
    
    def _analyze_crud_dependencies(self, interfaces: List[Dict]) -> List[Dict]:
        """识别CRUD依赖"""
        # ... 实现代码
        pass
    
    def _analyze_auth_dependencies(self, interfaces: List[Dict]) -> List[Dict]:
        """识别认证依赖"""
        auth_interfaces = [i for i in interfaces if i.get('requires_auth')]
        login_interfaces = [i for i in interfaces if 'login' in i['name'].lower()]
        
        if not login_interfaces:
            return []
        
        dependencies = []
        login_id = login_interfaces[0]['id']
        
        for auth_api in auth_interfaces:
            if auth_api['id'] != login_id:
                dependencies.append({
                    'source_id': auth_api['id'],
                    'target_id': login_id,
                    'type': 'authentication',
                    'fields': ['token'],
                    'confidence': 0.95
                })
        
        return dependencies
```

---

**本部分总结**：
- ✓ 理解四种依赖类型的识别方法
- ✓ 掌握Neo4j图数据库的基本概念和查询
- ✓ 理解Kahn算法的拓扑排序原理
- ✓ 能够实现完整的依赖分析

下一部分将讲解测试用例生成：如何利用Few-shot和RAG生成高质量的测试代码。

