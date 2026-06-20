"""图像资产检索单元测试（mock Neo4j）"""
import pytest
from pydantic import ValidationError
from unittest.mock import patch

from app.agent.schemas import ImageRetrieveRequest, ImageAsset


# ── Request Schema ────────────────────────────────────────────────────────────

def test_image_request_valid():
    req = ImageRetrieveRequest(node_ids=["n1"], body_regions=["腰椎"], role="technician")
    assert req.role == "technician"


def test_image_request_extra_field_rejected():
    with pytest.raises(ValidationError):
        ImageRetrieveRequest(node_ids=[], cypher="MATCH (n) RETURN n")


# ── ImageAsset 模型 ───────────────────────────────────────────────────────────

def test_image_asset_not_diagnostic_default():
    asset = ImageAsset(image_id="img1", title="腰椎示意图")
    assert asset.not_diagnostic is True, "图片必须标记 not_diagnostic=True"


def test_image_asset_ai_generated_flag():
    asset = ImageAsset(image_id="img2", image_type="ai_generated", is_ai_generated=True)
    assert asset.is_ai_generated is True


# ── data_gap 场景（图谱无 ImageAsset 节点）───────────────────────────────────

def test_retrieve_returns_data_gap_when_no_image_assets():
    """当图谱无 ImageAsset 且 manifest 无匹配时返回 data_gap，不崩溃"""
    from app.agent.image_retriever import retrieve_images
    import app.agent.image_retriever as ir
    ir._image_asset_exists = None
    with patch("app.agent.image_retriever.run_query", return_value=[{"c": 0}]):
        # 使用不会匹配 manifest 中任何 trigger_point_id 的 node_ids
        req = ImageRetrieveRequest(node_ids=["__no_such_tp__"])
        resp = retrieve_images(req)
    assert resp.data_gap is True
    assert resp.images == []
    assert resp.total == 0


def test_get_all_images_data_gap():
    """GET /graph/images 当 Neo4j 无 ImageAsset 时回退到 manifest，有图片则 data_gap=False"""
    from app.agent.image_retriever import get_all_images
    import app.agent.image_retriever as ir
    ir._image_asset_exists = None
    with patch("app.agent.image_retriever.run_query", return_value=[{"c": 0}]):
        resp = get_all_images()
    # manifest 有图片时 data_gap 为 False
    assert resp.data_gap is False
    assert resp.total >= 1


def test_retrieve_with_mock_image_asset():
    """有 ImageAsset 节点时正确返回，且 not_diagnostic=True"""
    from app.agent.image_retriever import retrieve_images
    import app.agent.image_retriever as ir
    ir._image_asset_exists = True  # 强制已存在

    mock_image = {
        "image_id": "img-001",
        "title": "腰椎 L4-L5 示意图",
        "image_type": "anatomy",
        "file_path": "/images/l4l5.png",
        "body_region": "腰椎",
        "review_status": "NEED_REVIEW",
    }

    with patch("app.agent.image_retriever.run_query", return_value=[{"image": mock_image}]):
        req = ImageRetrieveRequest(node_ids=["node-l4l5"])
        resp = retrieve_images(req)

    assert resp.data_gap is False
    assert len(resp.images) == 1
    assert resp.images[0].not_diagnostic is True
    assert resp.images[0].title == "腰椎 L4-L5 示意图"


def test_customer_role_filter():
    """顾客角色只返回标记了 customer 的图片"""
    from app.agent.image_retriever import retrieve_images
    import app.agent.image_retriever as ir
    ir._image_asset_exists = True

    mock_images = [
        {"image_id": "img-cust", "title": "顾客图", "applicable_roles": ["customer"], "review_status": "READY"},
        {"image_id": "img-tech", "title": "技师图", "applicable_roles": ["technician"], "review_status": "READY"},
    ]

    def mock_run(q, params=None, single=False):
        return [{"image": img} for img in mock_images]

    with patch("app.agent.image_retriever.run_query", side_effect=mock_run):
        req = ImageRetrieveRequest(node_ids=["n1"], role="customer")
        resp = retrieve_images(req)

    titles = [img.title for img in resp.images]
    assert "顾客图" in titles
    assert "技师图" not in titles
