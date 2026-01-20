"""
根据UI特征构建自动化测试资产
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import yaml  # type: ignore
from loguru import logger  # type: ignore

from app.ai.script_generator import script_generator


@dataclass
class ScreenshotMeta:
    """截图元信息"""
    page_title: Optional[str]
    page_url: Optional[str]
    platform: str
    project_id: Optional[int] = None
    screenshot_id: Optional[int] = None


class TestAssetBuilder:
    """
    将多模态UI特征转换为脚本、蓝图、风险画像等结构化测试资产
    """

    DEFAULT_TEST_SCENARIO = "AI自动化巡检"

    async def build_assets(
        self,
        *,
        features: Dict[str, Any],
        llm_summary: Optional[Dict[str, Any]],
        screenshot_meta: ScreenshotMeta,
        transition_graph: Optional[Dict[str, Any]] = None,
        test_scenario: Optional[str] = None,
    ) -> Dict[str, Any]:
        """主流程：生成脚本与配套元数据"""
        components = self._extract_components(features)
        logger.debug(
            "Building test assets for screenshot %s, components=%d",
            screenshot_meta.screenshot_id,
            len(components),
        )

        blueprint = self._build_ui_blueprint(features, llm_summary, screenshot_meta, components)
        risk_profile = self._compute_risk_profile(blueprint, features.get("business_context", {}))
        scenario_matrix = self._build_scenario_matrix(blueprint, features, transition_graph)
        blueprint_yaml = self._render_blueprint_yaml(
            blueprint=blueprint,
            risk_profile=risk_profile,
            scenario_matrix=scenario_matrix,
            llm_summary=llm_summary,
        )

        playwright_script = await self._generate_playwright_script(
            components=components,
            features=features,
            screenshot_meta=screenshot_meta,
            transition_graph=transition_graph,
            test_scenario=test_scenario or self.DEFAULT_TEST_SCENARIO,
        )

        return {
            "ui_blueprint": blueprint,
            "risk_profile": risk_profile,
            "scenario_matrix": scenario_matrix,
            "blueprint_yaml": blueprint_yaml,
            "playwright_script": playwright_script,
        }

    def _extract_components(self, features: Dict[str, Any]) -> List[Dict[str, Any]]:
        ui_components = features.get("ui_components", {})
        components = ui_components.get("components") or []
        if not isinstance(components, list):
            return []
        return components

    def _build_ui_blueprint(
        self,
        features: Dict[str, Any],
        llm_summary: Optional[Dict[str, Any]],
        screenshot_meta: ScreenshotMeta,
        components: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        grouped, action_catalog = self._group_components(components)
        primary_actions = self._select_primary_actions(components)

        blueprint = {
            "page": {
                "title": screenshot_meta.page_title or "未命名界面",
                "url": screenshot_meta.page_url,
                "platform": screenshot_meta.platform,
                "business_context": features.get("business_context", {}),
                "layout": features.get("layout_structure", {}),
            },
            "analysis": {
                "llm_overview": (llm_summary or {}).get("analysis") if llm_summary else None,
                "component_clusters": grouped,
                "action_catalog": action_catalog,
                "primary_actions": primary_actions,
            },
            "observability": {
                "text_elements": features.get("text_elements", {}),
                "component_count": len(components),
                "interactive_count": sum(1 for c in components if c.get("interactive")),
            },
        }
        return blueprint

    def _group_components(
        self,
        components: List[Dict[str, Any]],
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        grouping: Dict[str, Dict[str, Any]] = {}
        action_catalog: Dict[str, Dict[str, Any]] = {}

        for idx, component in enumerate(components):
            comp_type = (component.get("type") or "unknown").lower()
            entry = grouping.setdefault(
                comp_type,
                {
                    "type": comp_type,
                    "count": 0,
                    "operations": set(),
                    "labels": [],
                },
            )
            entry["count"] += 1
            entry["operations"].update(component.get("possible_actions", []))
            label = component.get("text") or component.get("description")
            if label:
                entry["labels"].append(label[:60])

            selector = self._resolve_selector(component)
            component_id = f"{comp_type}_{idx}"
            action_catalog[component_id] = {
                "id": component_id,
                "type": comp_type,
                "label": label or comp_type,
                "selector": selector,
                "actions": component.get("possible_actions", []),
                "assertion_hint": component.get("assertion_hint"),
                "interaction_priority": component.get("interaction_priority", 0),
            }

        grouped_list: List[Dict[str, Any]] = []
        for item in grouping.values():
            grouped_list.append(
                {
                    "type": item["type"],
                    "count": item["count"],
                    "operations": sorted(item["operations"]),
                    "sample_labels": item["labels"][:5],
                }
            )

        action_catalog_list = sorted(
            action_catalog.values(),
            key=lambda a: a.get("interaction_priority", 0),
            reverse=True,
        )

        return grouped_list, action_catalog_list

    def _select_primary_actions(
        self,
        components: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        ranked = sorted(
            components,
            key=lambda c: c.get("interaction_priority", 0),
            reverse=True,
        )
        primary_actions: List[Dict[str, Any]] = []
        for component in ranked[:8]:
            selector = self._resolve_selector(component)
            if not selector:
                continue
            primary_actions.append(
                {
                    "label": component.get("text")
                    or component.get("description")
                    or component.get("type"),
                    "component_type": component.get("type"),
                    "selector": selector,
                    "actions": component.get("possible_actions", []),
                    "assertion_hint": component.get("assertion_hint"),
                }
            )
        return primary_actions

    def _compute_risk_profile(
        self,
        blueprint: Dict[str, Any],
        business_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        component_density = blueprint.get("observability", {}).get("component_count", 0)
        interactive_count = blueprint.get("observability", {}).get("interactive_count", 0)
        primary_actions = len(blueprint.get("analysis", {}).get("primary_actions", []))
        flow_complexity = len(blueprint.get("analysis", {}).get("component_clusters", []))

        score = 0.2
        drivers: List[Tuple[str, float]] = []

        if component_density > 25:
            score += 0.25
            drivers.append(("组件密度大于25", 0.25))
        elif component_density > 15:
            score += 0.15
            drivers.append(("组件密度大于15", 0.15))

        if interactive_count > 10:
            score += 0.2
            drivers.append(("可交互元素超过10个", 0.2))

        if primary_actions >= 6:
            score += 0.2
            drivers.append(("关键操作较多", 0.2))
        elif primary_actions >= 3:
            score += 0.1
            drivers.append(("存在多个关键操作", 0.1))

        if flow_complexity >= 6:
            score += 0.15
            drivers.append(("界面复杂度高", 0.15))

        scenario = (business_context or {}).get("scenario")
        if scenario in {"login", "payment", "订单", "权限"}:
            score += 0.2
            drivers.append(("高风险业务场景", 0.2))

        score = min(score, 1.0)

        level = "低"
        if score >= 0.75:
            level = "高"
        elif score >= 0.45:
            level = "中"

        return {
            "overall_score": round(score, 3),
            "overall_level": level,
            "drivers": [{"reason": reason, "weight": round(weight, 3)} for reason, weight in drivers],
            "metrics": {
                "component_density": component_density,
                "interactive_elements": interactive_count,
                "primary_actions": primary_actions,
                "cluster_count": flow_complexity,
            },
        }

    def _build_scenario_matrix(
        self,
        blueprint: Dict[str, Any],
        features: Dict[str, Any],
        transition_graph: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        primary_actions = blueprint.get("analysis", {}).get("primary_actions", [])
        scenarios: List[Dict[str, Any]] = []

        if primary_actions:
            main_flow_steps = [
                {
                    "action": action.get("actions", ["click"])[0] if action.get("actions") else "click",
                    "target": action.get("label"),
                    "selector": action.get("selector"),
                }
                for action in primary_actions[:4]
            ]
            scenarios.append(
                {
                    "id": "smoke-path",
                    "goal": "关键路径冒烟",
                    "preconditions": ["用户已登录或具备访问权限"],
                    "steps": main_flow_steps,
                    "assertions": [
                        action.get("assertion_hint") or "visible"
                        for action in primary_actions[:2]
                    ],
                }
            )

        if transition_graph:
            edges = transition_graph.get("edges", [])
            if edges:
                scenarios.append(
                    {
                        "id": "navigation-check",
                        "goal": "跨页面导航验证",
                        "preconditions": ["具备页面访问权限"],
                        "steps": [
                            {
                                "action": "navigate",
                                "source": edge.get("source"),
                                "target": edge.get("target"),
                            }
                            for edge in edges[:5]
                        ],
                        "assertions": ["transition_recorded"],
                    }
                )

        table_components = [
            c
            for c in features.get("ui_components", {}).get("components", [])
            if (c.get("type") or "").lower() in {"table", "grid", "list"}
        ]
        if table_components:
            table_selector = self._resolve_selector(table_components[0])
            scenarios.append(
                {
                    "id": "data-visibility",
                    "goal": "数据表格可见性",
                    "preconditions": ["存在测试数据"],
                    "steps": [
                        {
                            "action": "assert_rows",
                            "selector": table_selector,
                            "expectation": "row_count>=1",
                        }
                    ],
                    "assertions": ["table_rows_visible"],
                }
            )

        return scenarios

    def _render_blueprint_yaml(
        self,
        *,
        blueprint: Dict[str, Any],
        risk_profile: Dict[str, Any],
        scenario_matrix: List[Dict[str, Any]],
        llm_summary: Optional[Dict[str, Any]],
    ) -> str:
        payload = {
            "page": blueprint.get("page"),
            "analysis": blueprint.get("analysis"),
            "risk": risk_profile,
            "scenarios": scenario_matrix,
        }
        if llm_summary:
            payload["llm_summary"] = llm_summary
        try:
            return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
        except Exception as exc:  # pragma: no cover
            logger.warning(f"Failed to render blueprint yaml: {exc}")
            return ""

    async def _generate_playwright_script(
        self,
        *,
        components: List[Dict[str, Any]],
        features: Dict[str, Any],
        screenshot_meta: ScreenshotMeta,
        transition_graph: Optional[Dict[str, Any]],
        test_scenario: str,
    ) -> str:
        page_flow = [
            {
                "page_title": screenshot_meta.page_title,
                "page_url": screenshot_meta.page_url,
                "ui_components": components,
                "business_context": features.get("business_context", {}),
                "transition": None,
            }
        ]
        try:
            script = await script_generator.generate_test_script(
                elements_data=components,
                platform=screenshot_meta.platform,
                test_scenario=test_scenario,
                transition_graph=transition_graph,
                business_context=features.get("business_context"),
                page_flow=page_flow,
            )
            return script
        except Exception as exc:
            logger.error(f"Failed to generate Playwright script: {exc}")
            return "# 脚本生成失败，请检查日志"

    def _resolve_selector(self, component: Dict[str, Any]) -> Optional[str]:
        selector = component.get("selector")
        if isinstance(selector, dict):
            selector = selector.get("locator") or selector.get("value")
        if isinstance(selector, str) and selector:
            return selector
        for candidate in component.get("selector_candidates", []):
            locator = candidate.get("locator")
            if locator:
                return locator
        text = component.get("text")
        if text:
            return f"page.get_by_text('{text[:30]}')"
        return None


test_asset_builder = TestAssetBuilder()


