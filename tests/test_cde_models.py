"""Tests for CDE data models."""

import pytest
from cde.models import PatentRecord, PatentDeclaration


class TestPatentRecord:
    def test_from_api_record_basic(self):
        api_data = {
            "smidCode": "abc123",
            "slh": "CYHS2601207",
            "ypmc": "盐酸万古霉素",
            "yplx": "化学药品",
            "zclx": "3类",
            "qymc": "华益药业",
            "cbrq": "2026-05-28",
            "cyrqymc": "Azurity",
            "cyrpzwh": "国药准字HJ20250070",
            "gksj": "2026-05-28 23:20:16",
        }
        record = PatentRecord.from_api_record(api_data)
        assert record.smidCode == "abc123"
        assert record.slh == "CYHS2601207"
        assert record.ypmc == "盐酸万古霉素"
        assert record.detail_fetched is False

    def test_from_api_record_empty(self):
        record = PatentRecord.from_api_record({})
        assert record.smidCode == ""
        assert record.detail_fetched is False

    def test_to_dict(self):
        record = PatentRecord(smidCode="test", ypmc="阿莫西林")
        d = record.to_dict()
        assert d["smidCode"] == "test"
        assert d["ypmc"] == "阿莫西林"
        assert d["detail_fetched"] is False

    def test_merge_detail(self):
        record = PatentRecord(smidCode="abc")
        detail_data = {
            "smidCode": "abc",
            "jx": "口服溶液剂",
            "gg": "3.75g",
            "lxr": "张三",
            "lxdh": "13800138000",
            "txdz": "北京市朝阳区",
            "dzyx": "test@example.com",
            "zldjSmgxList": [
                {
                    "djdzlh": "ZL202010000001.0",
                    "qlyqxbh": "1",
                    "zlsmlx": "4.1类",
                    "bz": "无",
                },
                {
                    "djdzlh": "ZL202010000002.0",
                    "qlyqxbh": "2-5",
                    "zlsmlx": "4.2类",
                    "bz": "",
                },
            ],
        }
        declarations = record.merge_detail(detail_data)
        assert record.jx == "口服溶液剂"
        assert record.gg == "3.75g"
        assert record.lxr == "张三"
        assert record.detail_fetched is True
        assert len(declarations) == 2
        assert declarations[0].djdzlh == "ZL202010000001.0"
        assert declarations[0].zlsmlx == "4.1类"
        assert declarations[1].zlsmlx == "4.2类"

    def test_merge_detail_empty_list(self):
        record = PatentRecord(smidCode="abc")
        detail_data = {
            "jx": "片剂",
            "zldjSmgxList": [],
        }
        declarations = record.merge_detail(detail_data)
        assert record.jx == "片剂"
        assert len(declarations) == 0


class TestPatentDeclaration:
    def test_to_dict(self):
        decl = PatentDeclaration(
            smidCode="abc",
            djdzlh="ZL202010000001.0",
            zlsmlx="3类",
        )
        d = decl.to_dict()
        assert d["smidCode"] == "abc"
        assert d["djdzlh"] == "ZL202010000001.0"

    def test_default_values(self):
        decl = PatentDeclaration()
        assert decl.smidCode == ""
        assert decl.djdzlh == ""
        assert decl.zlsmlx == ""
