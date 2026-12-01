"""What Settings lets the user download, delete or tick (D-052, D-056): finds who owns an asset, refuses deleting what
is being used, and turns the owner's refusals into HTTP errors. It names no engine."""
from __future__ import annotations

from collections.abc import Callable

from ..core.assets import AssetBusy, AssetNotFound, AssetOwner, AssetRefused
from ..ocr.assets import OWNERS as OCR_OWNERS
from .errors import Conflict, Invalid, NotFound
from .speech import Speech


def _call(action: Callable[[str], None], asset_id: str) -> None:
    try:
        action(asset_id)
    except AssetNotFound:
        raise NotFound("No such asset") from None
    except AssetRefused as e:
        raise Invalid(str(e)) from None
    except AssetBusy as e:
        raise Conflict(str(e)) from None


class Assets:
    """busy_voices: the voices conversions are reading with. busy_scans: the languages of the scans being cleaned."""

    def __init__(self, speech: Speech, busy_voices: Callable[[], set[str]],
                 busy_scans: Callable[[], set[str]]) -> None:
        self.speech = speech
        self._busy_voices = busy_voices
        self._busy_scans = busy_scans

    @staticmethod
    def ocr_owners() -> dict[str, str]:
        """Scan language -> the id of the OCR engine that reads it, for those installed from Settings."""
        return {lang: owner.id for owner in OCR_OWNERS.values() for lang in owner.scan_languages}

    def _owner(self, owner_id: str) -> AssetOwner:
        return OCR_OWNERS[owner_id] if owner_id in OCR_OWNERS else self.speech.engine(owner_id)

    def groups(self, owner_id: str) -> dict:
        return {"engine": owner_id, "groups": [g.public() for g in self._owner(owner_id).asset_groups()]}

    def install(self, owner_id: str, asset_id: str) -> dict:
        """Start a download (poll groups() to follow it) or tick a voice. Nothing happens when it is there already."""
        _call(self._owner(owner_id).install_asset, asset_id)
        return self.groups(owner_id)

    def delete(self, owner_id: str, asset_id: str) -> dict:
        """Delete or untick. Refused while a queued or running conversion reads with one of the asset's voices, or
        while a scan in one of its languages is being cleaned."""
        owner = self._owner(owner_id)
        asset = next((a for g in owner.asset_groups() for a in g.assets if a.id == asset_id), None)
        # An asset the engine doesn't list right now (a Kokoro v1.0 Chinese voice while v1.1-zh hides them) may still
        # be a voice: check its id then.
        voices = set(asset.voices) if asset is not None else {asset_id}
        if voices & self._busy_voices():
            raise Conflict("A conversion is using this voice: wait for it or cancel it first")
        if asset is not None and set(asset.scan_languages) & self._busy_scans():
            raise Conflict("A scan that needs this is being cleaned: wait for it to finish")
        _call(owner.delete_asset, asset_id)
        return self.groups(owner_id)
