"""Patch Streamlit's bundled index.html against browser translation DOM mutations."""
from pathlib import Path

import streamlit

_MARKER = "<!-- secop-dom-guard -->"
_GUARD_SNIPPET = """<!-- secop-dom-guard -->
    <meta name="google" content="notranslate" />
    <script>
    (function () {
      if (typeof Node === "function" && Node.prototype) {
        var origRemoveChild = Node.prototype.removeChild;
        Node.prototype.removeChild = function (child) {
          if (child && child.parentNode !== this) {
            if (typeof console !== "undefined" && console.warn) {
              console.warn("[secop-dom-guard] Ignored mismatched removeChild");
            }
            return child;
          }
          return origRemoveChild.apply(this, arguments);
        };
        var origInsertBefore = Node.prototype.insertBefore;
        Node.prototype.insertBefore = function (newNode, refNode) {
          if (refNode && refNode.parentNode !== this) {
            if (typeof console !== "undefined" && console.warn) {
              console.warn("[secop-dom-guard] Ignored mismatched insertBefore");
            }
            if (newNode instanceof Node) {
              return origInsertBefore.call(this, newNode, null);
            }
            return newNode;
          }
          return origInsertBefore.apply(this, arguments);
        };
      }
    })();
    </script>"""


def patch_index_html(path: Path | None = None) -> Path:
    target = path or (Path(streamlit.__file__).parent / "static" / "index.html")
    content = target.read_text(encoding="utf-8")
    if _MARKER in content:
        return target
    if '<html lang="en">' not in content or "<head>" not in content:
        raise RuntimeError(f"Unexpected Streamlit index.html structure in {target}")
    updated = content.replace(
        '<html lang="en">',
        '<html lang="es" translate="no" class="notranslate">',
        1,
    ).replace(
        "<head>",
        "<head>\n    " + _GUARD_SNIPPET,
        1,
    )
    assert '<html lang="es" translate="no" class="notranslate">' in updated
    assert '<meta name="google" content="notranslate" />' in updated
    assert _MARKER in updated
    target.write_text(updated, encoding="utf-8")
    return target


if __name__ == "__main__":
    patched = patch_index_html()
    print("Patched Streamlit index:", patched)
