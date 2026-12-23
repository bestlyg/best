"""内联来源和外部动态来源均遵循同一批量回读契约。"""

from dataclasses import dataclass

from .models import ReadStatus, SourceReadResult
from .ports import SourceProvider


@dataclass(frozen=True)
class TextSelector:
    """用左闭右开的字符区间定位内联来源中被引用的原文。"""

    start_char: int
    end_char: int

    def __post_init__(self):
        if (
            type(self.start_char) is not int
            or type(self.end_char) is not int
            or not 0 <= self.start_char < self.end_char
        ):
            raise ValueError("Invalid text selector")


class InlineSourceProvider(SourceProvider):
    """在授权空间内直接回读来源记录携带的正文。"""

    provider_id = "inline"
    selector_model = TextSelector

    async def read_many(self, connection, refs, access):
        outputs = []
        for source in refs:
            ref = source.ref
            if ref.space not in access.read_spaces:
                status = ReadStatus.DENIED
            elif source.withdrawn:
                status = ReadStatus.DELETED
            elif source.text is None:
                status = ReadStatus.NO_CONTENT
            else:
                status = ReadStatus.OK
            outputs.append(
                SourceReadResult(
                    ref,
                    status,
                    source.text if status == ReadStatus.OK else None,
                    ref.source_version if status == ReadStatus.OK else None,
                )
            )
        return outputs
