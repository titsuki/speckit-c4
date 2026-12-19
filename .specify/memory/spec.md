<!-- speckit-memory:start -->
# Spec Kit C4 の利用要件

開発者が Memory の同期で現在の構成を把握し、レビュー時に同じモデルから
System Context と Container を確認するための拡張。仕様の意図 E00029 に対し、
文書登録と手動更新が実装されている。E00008 (extension.yml)、E00010 (memory-plugin.json)、
E00012 (commands/refresh.md)

- 対応する FastAPI のルート、フォーム、保存処理、外部サービス設定を照合し、
  要素と関係を証拠に結び付ける。対象が絞れない場合は未確認とする。
  E00007 (c4scan.py)、E00005 (c4doc.py)
- 決済連携の削除と再同期で古い関係を消し、管理領域外のメモを保つことを
  結合テストの対象としている。E00033 (tests/test_memory.py)
- 図はローカルで出力する。実際のサービスの稼働状況、利用者の権限、
  決済の成功は判定しない。E00004 (README.md)、E00024 (speckit_c4/export.py)
- 保守者向けに初回の版更新と不正な更新の拒否をテストする。実際の公開は未確認。
  E00034 (tests/test_release.py)

### Evidence references

- E00004: `README.md`
- E00005: `c4doc.py`
- E00007: `c4scan.py`
- E00008: `extension.yml`
- E00010: `memory-plugin.json`
- E00012: `commands/refresh.md`
- E00024: `speckit_c4/export.py`
- E00029: Supplementary intent summarized in this document (implementation status stated above).
- E00033: `tests/test_memory.py`
- E00034: `tests/test_release.py`
<!-- speckit-memory:end -->
