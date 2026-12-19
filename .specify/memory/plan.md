<!-- speckit-memory:start -->
# 実装構成

1. Memory の文書プラグインが c4.md を登録する。手動更新は導入確認後、
   同じ同期を一度呼ぶ。E00010 (memory-plugin.json)、E00022 (scripts/check_memory.py)、E00012 (commands/refresh.md)
2. 生成器は入力 JSON から証拠を検査し、Python の構文、HTML のフォームと
   INI の設定を静的に解析する。E00009 (generate.py)、E00007 (c4scan.py)
3. 共通のモデルから二つのビューの DSL と根拠表を作り、本文を 256,000 バイト以内に
   制限して返す。保存は Memory が担当する。E00006 (c4model.py)、E00005 (c4doc.py)
4. 図の出力時にデータから DSL を再構成し、一致したモデルを一時領域で
   Structurizr に渡す。E00024 (speckit_c4/export.py)、E00013 (docs/adr/0001-model.md)

テストには入力不正、証拠不足、決定性、図の境界と方向、導入と再同期の確認がある。
実ツールのテストは環境依存のためスキップの有無を確認する。
E00032 (tests/test_generator.py)、E00031 (tests/test_export.py)、E00033 (tests/test_memory.py)

### Evidence references

- E00005: `c4doc.py`
- E00006: `c4model.py`
- E00007: `c4scan.py`
- E00009: `generate.py`
- E00010: `memory-plugin.json`
- E00012: `commands/refresh.md`
- E00013: `docs/adr/0001-model.md`
- E00022: `scripts/check_memory.py`
- E00024: `speckit_c4/export.py`
- E00031: `tests/test_export.py`
- E00032: `tests/test_generator.py`
- E00033: `tests/test_memory.py`
<!-- speckit-memory:end -->
