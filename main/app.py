import io
import json
import zipfile
from dataclasses import dataclass, field


def normalize_biome_key(name: str) -> str:
    key = name.strip().lower()
    if key.startswith("minecraft:"):
        key = key.split(":", 1)[1]
    return key.replace("_", "-")


@dataclass
class DimensionBiomeMap:
    replacements: dict[str, str] = field(default_factory=dict)
    default_replacement: str | None = None

    def resolve(self, biome_name: str) -> str:
        key = normalize_biome_key(biome_name)
        if key in self.replacements:
            return self.replacements[key]
        if self.default_replacement:
            return self.default_replacement
        return key


@dataclass
class BiomePackStore:
    dimensions: dict[str, DimensionBiomeMap] = field(default_factory=dict)

    def resolve(self, dimension: str, biome_name: str) -> str:
        dim_map = self.dimensions.get(normalize_biome_key(dimension))
        if not dim_map:
            return normalize_biome_key(biome_name)
        return dim_map.resolve(biome_name)


def parse_mapping_text(raw: str, ext: str) -> dict:
    if ext == ".json":
        return json.loads(raw)
    replacements: dict[str, str] = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "->" in line:
            src, dst = line.split("->", 1)
        elif "=" in line:
            src, dst = line.split("=", 1)
        else:
            continue
        replacements[src.strip()] = dst.strip()
    return {"replacements": replacements}


def load_biome_zip_bytes(data: bytes) -> BiomePackStore:
    store = BiomePackStore()
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            # Reject zip-slip paths
            clean_name = info.filename.replace("\\", "/")
            if clean_name.startswith("/") or ".." in clean_name.split("/"):
                continue
            base = clean_name.rsplit("/", 1)[-1].lower()
            stem, ext = base.rsplit(".", 1) if "." in base else (base, "")
            ext = f".{ext}" if ext else ""
            if stem not in ("overworld", "nether", "end"):
                continue
            raw = zf.read(info.filename).decode("utf-8")
            parsed = parse_mapping_text(raw, ext)
            replacements = {
                normalize_biome_key(k): normalize_biome_key(v)
                for k, v in parsed.get("replacements", {}).items()
            }
            default_rep = parsed.get("default_replacement")
            store.dimensions[stem] = DimensionBiomeMap(
                replacements=replacements,
                default_replacement=normalize_biome_key(default_rep) if default_rep else None,
            )
    return store
