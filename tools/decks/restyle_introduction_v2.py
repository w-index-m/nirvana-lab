"""ニルヴァーナ紹介資料 v2(docs/slides/nirvana-introduction-v2*.pptx)の見た目を、
ほかの資料と同じ基準(tools/decks/deck_style.js の STD、元は syslog-analyzer の使い方パワポ)にそろえる。

この資料には生成スクリプトが無く、python-pptx で直接直してきたので、作り直さずに色と地だけを置き換える。
文字・数字・画像・配置・枚数は変えない。

    python3 tools/decks/restyle_introduction_v2.py docs/slides/nirvana-introduction-v2.pptx
    python3 tools/decks/restyle_introduction_v2.py docs/slides/nirvana-introduction-v2.en.pptx

- 黒地(070D17)の資料を白地にする。表紙(slideLayout2 のスライド)だけは基準の表紙と同じ濃い青緑の地。
- スライドの中のテーマ色の参照(schemeClr)は、白地で読める 6 桁の色に置き換える(テーマ色を変えても
  文字が白のままにならないように)。
- 中身のレイアウトに、基準と同じ琥珀色の帯を上に足し、黒地用の六角形の地模様は外す。
- 見出しは基準どおりメイリオ・左寄せ・濃い青緑(英語版の書体は Calibri のまま)。
- 書き出しは [Content_Types].xml を先頭、フォルダの項目なし、deflate(PowerPoint が読めなかった件の対策)。
何度流しても同じ結果になる(置き換え後の色は置き換え表に無く、帯は名前で見て二重に足さない)。
"""
import re
import sys
import zipfile

STD = dict(ink="16202A", deep="0E3B43", deep2="12505A", paper="FFFFFF", mist="EEF4F4", amber="F2A541",
           teal="1F8A7E", red="C8433F", blue="2F6690", gray="5F6B7A", line="CFDCDC", pale="C9DCDC",
           leaf="2E8B57", sub="4D5B66", green="3ECF8E", foot="8FB3B6")

# 白地のスライドでの色(元の黒地の資料での役割 → 白地での色)
LIGHT_SCHEME = {
    "bg1": STD["deep"], "lt1": STD["deep"],    # 白い強調の文字 → 濃い青緑
    "bg2": STD["ink"], "lt2": STD["ink"],      # 薄い本文 → 濃い文字
    "tx2": STD["mist"], "dk2": STD["mist"],    # 濃紺のカード → 薄いカード
    "tx1": STD["paper"], "dk1": STD["paper"],  # 黒い地 → 白
    "accent1": STD["teal"], "accent2": "D68A1E", "accent3": STD["red"], "accent4": STD["blue"],
    "accent5": STD["leaf"], "accent6": STD["gray"], "hlink": STD["teal"], "folHlink": STD["blue"],
}
LIGHT_RGB = {
    "070D17": STD["paper"],   # 地と同じ色の枠線
    "1D2C42": STD["line"],    # 表の罫線
    "13213A": STD["mist"],
    "DBE6F3": STD["ink"],
    "8BA0B8": STD["gray"],
    "15171C": STD["ink"],
    "4FD6E8": STD["teal"], "F2A93B": "D68A1E", "F2C23B": "D68A1E", "FF5A6A": STD["red"],
    "A98BFF": STD["blue"], "5FE0A0": STD["leaf"],
}
# 表紙(濃い地)での色
DEEP_SCHEME = {
    "bg1": STD["paper"], "lt1": STD["paper"], "bg2": STD["pale"], "lt2": STD["pale"],
    "tx2": STD["deep2"], "dk2": STD["deep2"], "tx1": "0B2A30", "dk1": "0B2A30",
    "accent1": "7FC9BD", "accent2": STD["amber"], "accent3": "E8736F", "accent4": "9CC0E0",
    "accent5": STD["green"], "accent6": STD["foot"], "hlink": "7FC9BD", "folHlink": "9CC0E0",
}
DEEP_RGB = {"070D17": STD["deep"], "1D2C42": STD["deep2"], "13213A": STD["deep2"], "DBE6F3": STD["pale"],
            "8BA0B8": STD["foot"], "4FD6E8": "7FC9BD", "F2A93B": STD["amber"], "F2C23B": STD["amber"],
            "FF5A6A": "E8736F", "A98BFF": "9CC0E0", "5FE0A0": STD["green"]}

SLOTS = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"]
THEME = dict(dk1=STD["ink"], lt1=STD["paper"], dk2=STD["deep"], lt2=STD["mist"], accent1=STD["teal"], accent2=STD["amber"],
             accent3=STD["red"], accent4=STD["blue"], accent5=STD["gray"], accent6=STD["pale"], hlink=STD["teal"], folHlink=STD["gray"])

BAR_NAME = "standard amber band"
BAR = ('<p:sp><p:nvSpPr><p:cNvPr id="900" name="%s"/><p:cNvSpPr/><p:nvPr userDrawn="1"/></p:nvSpPr>'
       '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="109728"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
       '<a:solidFill><a:srgbClr val="%s"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr>'
       '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="ja-JP"/></a:p></p:txBody></p:sp>') % (BAR_NAME, STD["amber"])


def recolor(xml, scheme, rgb):
    # schemeClr は子要素(lumMod など)を持つことがあるので、開きタグごと置き換える(子は残す)
    def sc(m):
        v = m.group(1)
        if v not in scheme:
            raise SystemExit("置き換え表に無いテーマ色: %s" % v)
        tail = m.group(2)
        if tail == "/>":
            return '<a:srgbClr val="%s"/>' % scheme[v]
        return '<a:srgbClr val="%s">' % scheme[v]
    xml = re.sub(r'<a:schemeClr val="([A-Za-z0-9]+)"(/>|>)', sc, xml)
    # 子を持っていた schemeClr の閉じタグ
    xml = xml.replace("</a:schemeClr>", "</a:srgbClr>")
    return re.sub(r'<a:srgbClr val="([0-9A-Fa-f]{6})"', lambda m: '<a:srgbClr val="%s"' % rgb.get(m.group(1).upper(), m.group(1)), xml)


def set_bg(xml, color):
    return re.sub(r"<p:bg>.*?</p:bg>", '<p:bg><p:bgPr><a:solidFill><a:srgbClr val="%s"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>' % color, xml, count=1, flags=re.S)


def fonts(xml):
    # 見出しの明朝(HGS明朝E)を基準どおりメイリオに
    return xml.replace('typeface="HGS明朝E"', 'typeface="メイリオ"')


def titles(xml, color):
    # 中身のスライドの見出し: 基準どおり左寄せ・濃い青緑・28pt
    def fix(m):
        sp = m.group(0)
        sp = re.sub(r'<a:pPr(?![^>]*algn=)', '<a:pPr algn="l"', sp)
        sp = re.sub(r'(<a:pPr[^>]*?)algn="ctr"', r'\1algn="l"', sp)
        sp = re.sub(r'(<a:rPr[^>]*?)sz="3000"', r'\1sz="2800"', sp)
        sp = re.sub(r'(<a:rPr[^>]*>)<a:solidFill><a:srgbClr val="[0-9A-F]{6}"/></a:solidFill>', r'\1<a:solidFill><a:srgbClr val="%s"/></a:solidFill>' % color, sp)
        return sp
    return re.sub(r'<p:sp>(?:(?!</p:sp>).)*?<p:ph [^>]*type="title".*?</p:sp>', fix, xml, flags=re.S)


def theme_xml(xml):
    scheme = '<a:clrScheme name="Nirvana Lab">' + "".join('<a:%s><a:srgbClr val="%s"/></a:%s>' % (k, THEME[k], k) for k in SLOTS) + "</a:clrScheme>"
    xml = re.sub(r"<a:clrScheme\b.*?</a:clrScheme>", scheme, xml, count=1, flags=re.S)
    xml = re.sub(r'<a:font script="Jpan" typeface="[^"]*"/>', '<a:font script="Jpan" typeface="メイリオ"/>', xml)
    return xml.replace('<a:ea typeface=""/>', '<a:ea typeface="メイリオ"/>')


def main(path):
    zin = zipfile.ZipFile(path)
    parts = {i.filename: zin.read(i.filename) for i in zin.infolist() if not i.is_dir()}
    zin.close()
    # 表紙に使うレイアウト(背景が濃い、本文の placeholder がある slideLayout2)
    cover_layout = "ppt/slideLayouts/slideLayout2.xml"
    cover_slides = set()
    for n, b in parts.items():
        m = re.match(r"ppt/slides/_rels/(slide\d+)\.xml\.rels$", n)
        if m and b"slideLayout2.xml" in b:
            cover_slides.add("ppt/slides/%s.xml" % m.group(1))
    for n in list(parts):
        if not n.endswith(".xml"):
            continue
        x = parts[n].decode("utf-8")
        if n == "ppt/theme/theme1.xml":
            x = theme_xml(x)
        elif n in cover_slides or n == cover_layout:
            x = recolor(x, DEEP_SCHEME, DEEP_RGB)
            if n == cover_layout:
                x = set_bg(x, STD["deep"])
        elif n.startswith(("ppt/slides/slide", "ppt/slideLayouts/slideLayout", "ppt/slideMasters/slideMaster")):
            x = recolor(x, LIGHT_SCHEME, LIGHT_RGB)
            if n.startswith("ppt/slides/slide"):
                x = titles(x, STD["deep"])
            if n.startswith("ppt/slideMasters/"):
                x = re.sub(r'(<p:titleStyle><a:lvl1pPr[^>]*?)algn="ctr"', r'\1algn="l"', x)
            if n.startswith("ppt/slideLayouts/") and "<p:bg>" in x:
                x = set_bg(x, STD["paper"])
            if n == "ppt/slideLayouts/slideLayout3.xml":
                # 黒地用の六角形の地模様(画像)は外す(基準は無地の白)
                x = re.sub(r"<p:pic>.*?</p:pic>", "", x, flags=re.S)
            if n == "ppt/slideLayouts/slideLayout3.xml" and BAR_NAME not in x:
                # 中身のレイアウトの一番下(図形の並びの先頭)に琥珀の帯
                x = re.sub(r"(</p:grpSpPr>)", r"\1" + BAR, x, count=1)
            if n.startswith("ppt/slides/slide"):
                neg = re.search(r'<a:ext cx="-|<a:ext cx="\d+" cy="-', x)
                if neg:
                    raise SystemExit("%s: 大きさがマイナスの図形があります" % n)
        x = fonts(x)
        bad = re.search(r'<a:srgbClr val="((?![0-9A-Fa-f]{6}")[^"]*)"', x)
        if bad:
            raise SystemExit("%s: 6 桁でない色 %s" % (n, bad.group(1)))
        parts[n] = x.encode("utf-8")
    names = sorted(parts, key=lambda n: 0 if n == "[Content_Types].xml" else 1)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in names:
            zo.writestr(n, parts[n])
    print("wrote", path, "(cover slides: %d)" % len(cover_slides))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        main(p)
