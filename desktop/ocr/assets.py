"""The OCR engines' assets in Settings: the same kind of boxes as the TTS engines' (D-052, D-056).

OWNERS lists every OCR engine that can be installed from Settings, by its id in /engines/{id}/assets. The server takes
them from here and names none of them. They are not TTS engines, so they never appear in the Speech engine dropdown.
docTR (English scans) is not here: it is installed by hand (requirements-ocr.txt).
"""
from __future__ import annotations

from ..core.assets import Asset, AssetBusy, AssetGroup, AssetNotFound, AssetRefused
from . import zh_install

ZH_ASSET = "paddleocr"
ZH_STEPS = {"venv": "assets.ocr_zh.step_venv", "packages": "assets.ocr_zh.step_packages",
            "models": "assets.ocr_zh.step_models"}
ZH_INSTALLED = {"gpu": "assets.ocr_zh.installed_gpu", "cpu": "assets.ocr_zh.installed_cpu"}
ZH_NOT_INSTALLED = {"gpu": "assets.ocr_zh.not_installed_gpu", "cpu": "assets.ocr_zh.not_installed_cpu"}


class ZhOcrAssets:
    """The Chinese OCR (D-054): one asset, installed in three steps and slow to delete (D-055)."""

    id = "ocr-zh"
    scan_languages = ("zh",)

    def asset_groups(self) -> list[AssetGroup]:
        s = zh_install.zh_ocr.status()
        row_key, row_params, group_key, group_params = None, {}, None, {}
        if s["installing"]:
            step = s["step"]
            if step in ZH_STEPS:  # none in the moment between the last step and the end of the install
                row_key = ZH_STEPS[step]
                row_params = {"n": zh_install.STEPS.index(step) + 1, "steps": s["steps"]}
        elif s["removing"]:
            row_key = "assets.ocr_zh.deleting"
        elif not s["managed"]:
            group_key = "assets.ocr_zh.elsewhere"
        elif s["installed"]:
            group_key = ZH_INSTALLED[s["build"]]
        else:
            group_key, group_params = ZH_NOT_INSTALLED[s["build"]], {"mb": round(s["total_bytes"] / 1e6)}
        row = Asset(id=ZH_ASSET, label_key="assets.ocr_zh.name", size_bytes=s["total_bytes"],
                    installed=s["installed"], installing=s["installing"], removing=s["removing"],
                    done_bytes=s["done_bytes"], total_bytes=s["total_bytes"], status_key=row_key,
                    status_params=row_params, error=s["error"], installable=s["managed"], deletable=s["managed"],
                    in_use=s["in_use"], scan_languages=self.scan_languages)
        return [AssetGroup(id="ocr", kind="download", title_key="assets.ocr_zh.title",
                           about_key="assets.ocr_zh.about", assets=(row,), status_key=group_key,
                           status_params=group_params, confirm_delete_key="assets.ocr_zh.confirm_delete")]

    def install_asset(self, asset_id: str) -> None:
        self._call(zh_install.zh_ocr.install, asset_id)

    def delete_asset(self, asset_id: str) -> None:
        self._call(zh_install.zh_ocr.remove, asset_id)

    @staticmethod
    def _call(action, asset_id: str) -> None:
        if asset_id != ZH_ASSET:
            raise AssetNotFound(asset_id)
        try:
            action()
        except PermissionError as e:  # a venv of the user's own
            raise AssetRefused(str(e)) from None
        except RuntimeError as e:
            raise AssetBusy(str(e)) from None


OWNERS = {owner.id: owner for owner in (ZhOcrAssets(),)}
