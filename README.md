# きつねOC Auxiliary

Ubuntu / きつねOS用 `config.plist` 編集ツールです。
引数なしでGUI、CLIでも使えます。Python標準ライブラリのみ。

## できること

- config.plistの要約表示（SMBIOS / boot-args / csr-active-config /
  SecureBootModel / kext・ACPIの有効無効）
- boot-args の編集
- csr-active-config プリセット（enabled / partial / oclp / disabled）
- kextの有効／無効切り替え
- **保存前に必ずタイムスタンプ付きバックアップ**（`config.plist.bak-YYYYMMDDHHMMSS`）
- ocvalidateが見つかれば検証

## できないこと・注意

- 全項目のGUI編集はできません（よく使う項目だけ）
- 編集ミスで起動しなくなることがあります。バックアップと
  起動用USBを残してください

## 使い方

```bash
python3 kitsune_oc_auxiliary.py                    # GUI
python3 kitsune_oc_auxiliary.py show config.plist
python3 kitsune_oc_auxiliary.py set-boot-args config.plist "-v keepsyms=1"
python3 kitsune_oc_auxiliary.py toggle-kext config.plist WhateverGreen off
python3 kitsune_oc_auxiliary.py set-csr config.plist oclp
python3 kitsune_oc_auxiliary.py validate config.plist
```

## クレジット

オリジナル実装です。

- OCAuxiliaryTools: https://github.com/ic005k/OCAuxiliaryTools

## ライセンス

MIT（LICENSE参照）
