from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(r"E:\Personal Information\04沈阳计算所\大数据\yrbs-obesity-analysis")
OUT = ROOT / "document" / "课程设计报告_青少年肥胖调查分析.docx"
FIG = ROOT / "reports" / "figures"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_border(cell, color="D9D9D9", sz="6"):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), sz)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_cell_padding(cell, top=100, start=120, bottom=100, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn("w:" + side))
        if node is None:
            node = OxmlElement("w:" + side)
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def keep_with_next(paragraph):
    p_pr = paragraph._p.get_or_add_pPr()
    keep = OxmlElement("w:keepNext")
    p_pr.append(keep)


def add_page_field(paragraph):
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr)
    run._r.append(fld_char2)


def set_run_font(run, name="宋体", size=12, bold=False, italic=False, color="000000"):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor.from_string(color)


def style_paragraph(paragraph, first_line=True, space_after=6, line=1.5):
    paragraph.paragraph_format.line_spacing = line
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.space_before = Pt(0)
    if first_line:
        paragraph.paragraph_format.first_line_indent = Cm(0.74)


def add_body(doc, text, first_line=True, space_after=6):
    p = doc.add_paragraph()
    style_paragraph(p, first_line=first_line, space_after=space_after)
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_small(doc, text, first_line=False, align=None):
    p = doc.add_paragraph()
    style_paragraph(p, first_line=first_line, space_after=3, line=1.15)
    if align is not None:
        p.alignment = align
    r = p.add_run(text)
    set_run_font(r, size=10)
    return p


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    if level == 1:
        set_run_font(r, name="黑体", size=16, bold=True)
    elif level == 2:
        set_run_font(r, name="黑体", size=14, bold=True)
    else:
        set_run_font(r, name="黑体", size=12, bold=True)
    return p


def add_caption(doc, text, table=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    set_run_font(r, size=10, bold=True)
    return p


def add_table(doc, headers, rows, widths=None, font_size=9):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    hdr = table.rows[0]
    set_repeat_table_header(hdr)
    for i, value in enumerate(headers):
        cell = hdr.cells[i]
        cell.text = str(value)
        set_cell_shading(cell, "274C55")
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_padding(cell)
        set_cell_border(cell)
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                set_run_font(r, size=font_size, bold=True, color="FFFFFF")
        if widths:
            cell.width = Cm(widths[i])
    for ridx, row in enumerate(rows):
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = str(value)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_padding(cells[i])
            set_cell_border(cells[i])
            if ridx % 2 == 1:
                set_cell_shading(cells[i], "F3F7F6")
            for p in cells[i].paragraphs:
                p.paragraph_format.line_spacing = 1.15
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs:
                    set_run_font(r, size=font_size)
            if widths:
                cells[i].width = Cm(widths[i])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_figure(doc, path, caption, conclusion, width=15.0):
    if path.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(path), width=Cm(width))
        add_caption(doc, caption)
        add_body(doc, "图后结论：" + conclusion, first_line=False, space_after=8)
    else:
        add_placeholder(doc, caption + "（图片文件未找到）", conclusion)


def add_placeholder(doc, title, note):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    set_cell_border(cell, color="B7C9C8", sz="12")
    set_cell_shading(cell, "F5FAF9")
    set_cell_padding(cell, top=250, bottom=250, start=250, end=250)
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("【待补充图表】\n" + title + "\n" + note)
    set_run_font(r, size=11, color="52646B")
    doc.add_paragraph().paragraph_format.space_after = Pt(6)


def add_code(doc, text, label=None):
    if label:
        add_small(doc, label, first_line=False)
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    set_cell_shading(cell, "F3F5F5")
    set_cell_border(cell, color="D2D8D7", sz="6")
    set_cell_padding(cell, top=120, bottom=120, start=160, end=160)
    p = cell.paragraphs[0]
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(text)
    set_run_font(r, name="Consolas", size=8)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def chapter_break(doc):
    doc.add_page_break()


def load_csv(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fmt_pct(v):
    return f"{float(v) * 100:.2f}%"


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(3.17)
    sec.right_margin = Cm(3.17)
    sec.header_distance = Cm(1.27)
    sec.footer_distance = Cm(1.27)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "宋体"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    for level, size in ((1, 16), (2, 14), (3, 12)):
        st = styles[f"Heading {level}"]
        st.font.name = "黑体"
        st._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.paragraph_format.space_before = Pt(12 if level == 1 else 8)
        st.paragraph_format.space_after = Pt(6)
        st.paragraph_format.keep_with_next = True

    # Header and footer.
    header = sec.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = header.add_run("YRBS 青少年肥胖调查分析 · 课程设计报告")
    set_run_font(hr, size=9, color="6C7A7A")
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = footer.add_run("第 ")
    set_run_font(fr, size=9, color="6C7A7A")
    add_page_field(footer)
    fr2 = footer.add_run(" 页")
    set_run_font(fr2, size=9, color="6C7A7A")

    # Cover.
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(130)
    r = p.add_run("大数据技术课程设计报告")
    set_run_font(r, name="黑体", size=25, bold=True)
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_before = Pt(20)
    r = p2.add_run("基于多年度 YRBS 数据的青少年肥胖与健康行为分析")
    set_run_font(r, name="黑体", size=18, bold=True)
    add_small(doc, "可修改报告稿 · 数据范围：2013—2025 年七期全国调查", align=WD_ALIGN_PARAGRAPH.CENTER)
    add_small(doc, "课程名称：大数据技术    专业班级：________________    小组：________________", align=WD_ALIGN_PARAGRAPH.CENTER)
    add_small(doc, "组长：________________    指导教师：________________", align=WD_ALIGN_PARAGRAPH.CENTER)
    add_small(doc, "提交日期：2026 年 ____ 月 ____ 日", align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_page_break()

    # Abstract.
    add_heading(doc, "摘要", 1)
    add_body(doc, "本项目围绕 CDC 全国青少年风险行为调查（Youth Risk Behavior Survey，YRBS）开展多年度青少年肥胖与超重分析。项目使用 2013、2015、2017、2019、2021、2023 和 2025 年七期公开调查资料，共 105,694 条学生记录。研究从固定宽度原始文件出发，依据各年度 SAS 输入程序完成字段解码和语义映射，在保留原始行号、调查权重、分层和初级抽样单元的基础上，形成按年保存的 Parquet 清洗数据，并将结构化副本导入 MySQL。数据质量阶段重点检查了字段取值、缺失、权重有效性、重复和跨年度可比性；结局缺失记录按专题排除，没有为了得到完整表格而把未回答改成“否”。")
    add_body(doc, "分析部分分为两条线。第一条线是复杂抽样描述统计：按年份计算肥胖和超重的调查加权比例、95% 置信区间，并用设计 Wald F 检验比较人口、饮食和身体活动分组。肥胖粗率从 2013 年的 13.69% 上升到 2021 年的 16.34%，2025 年回落到 14.39%；超重率则从 16.57% 降至 13.32%。第二条线是研究性挖掘：以真实观测到的肥胖结局进行按年份隔离的分类实验，使用 2025 年作为留出测试集；同时对七期年度加权率做 2026 年探索性点外推。模型和外推结果都没有被包装成个人诊断或官方预测。")
    add_body(doc, "最终形成了一个桌面端 Web 看板，提供年度趋势、分组比较、数据质量、模型评估和 2026 年外推页面。趋势和分组图都显示置信区间、未加权样本量及图下解读，年份和统计口径可以交互切换。项目的主要价值不在于给出一个孤立的“最高年份”，而在于把调查设计、数据清洗、数据库管理、分析方法和可视化结果放到同一条可复现链路中。")
    add_small(doc, "关键词：YRBS；青少年肥胖；复杂抽样；数据清洗；PySpark；MySQL；ECharts", first_line=False)
    doc.add_page_break()

    # Contents.
    add_heading(doc, "目录", 1)
    contents = [
        "第1章 绪论", "1.1 选题背景与意义", "1.2 国内外研究与技术现状", "1.3 项目目标与主要工作",
        "第2章 需求分析与总体设计", "2.1 业务需求分析", "2.2 数据来源与规模说明", "2.3 系统总体架构设计", "2.4 技术路线与非功能要求",
        "第3章 数据采集与预处理", "3.1 数据采集方法", "3.2 数据清洗与转换", "3.3 缺失、异常与重复处理", "3.4 数据质量评估",
        "第4章 数据存储与管理", "4.1 存储方案选型与理由", "4.2 数据模型与表结构设计", "4.3 数据导入与管理操作", "4.4 Spark 批处理",
        "第5章 数据分析与挖掘", "5.1 分析目标与方法选择", "5.2 复杂抽样统计方法", "5.3 年度趋势结果", "5.4 分组关联结果", "5.5 分类模型实验", "5.6 2026 年探索性外推", "5.7 结果讨论",
        "第6章 数据可视化", "6.1 可视化设计方案", "6.2 关键图表展示与说明", "6.3 交互页面实现",
        "第7章 测试与结果讨论", "7.1 数据与接口测试", "7.2 可复现性检查", "7.3 项目不足",
        "第8章 总结与展望", "8.1 项目总结", "8.2 后续工作",
        "参考文献", "附录A 小组分工与工作量说明", "附录B 核心代码清单", "附录C 可替换图表清单",
    ]
    for idx, item in enumerate(contents, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.7 if re.match(r"\d+\.\d", item) else 0)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(f"{idx:02d}  {item}")
        set_run_font(r, size=11)
    add_small(doc, "说明：页码将在 Word 打开后根据最终排版更新；本稿按 A4、宋体小四、1.5 倍行距制作。", first_line=False)

    # Chapter 1.
    chapter_break(doc)
    add_heading(doc, "第1章 绪论", 1)
    add_heading(doc, "1.1 选题背景与意义", 2)
    add_body(doc, "青少年体重状态是一个很适合用数据工程方法重新审视的问题。它既有清楚的定义，又会受到年龄、性别、年级、饮食和身体活动等多种因素影响；更麻烦的是，调查数据往往来自复杂抽样，而不是一张可以直接做平均数的普通表格。只看某一年肥胖率多少，回答不了“这个数字是否具有代表性”“不同年份是否可比”“分组差异是否可能只是抽样波动”这些实际问题。")
    add_body(doc, "YRBS 由美国疾病控制与预防中心持续组织，围绕青少年健康风险行为和相关健康状况收集全国性调查资料。CDC 的年度报告和用户指南不仅提供问卷题目，还提供数据权重、分层、PSU 以及 BMI 派生指标[1-3]。对课程设计来说，这套数据的好处是来源公开、记录量超过十万、字段既有行为变量也有调查设计变量；它的难点也同样明显：七期问卷存在题号变化，派生变量不能只依赖同名字段，复杂抽样方差不能被普通均值替代。")
    add_body(doc, "本项目选择“基于多年度 YRBS 数据的青少年肥胖与健康行为分析”作为课程设计题目，原因不是追求一个很大的医疗平台，而是希望把一个边界清楚的真实问题做完整。项目最终回答三个问题：各波次肥胖与超重比例如何变化；同一年不同人口与行为分组的肥胖率是否存在差异；怎样把原始固定宽度文件变成可追溯、可分析、可展示的数据产品。")
    add_heading(doc, "1.2 国内外研究与技术现状", 2)
    add_body(doc, "国际上关于青少年肥胖的研究已经形成比较稳定的指标体系。CDC 和 NCHS 以年龄别 BMI 百分位数划分超重和肥胖，流行病学研究通常报告患病率、趋势和分层差异。Skinner 等对美国儿童肥胖长期变化的研究说明，单个年份的估计必须放在连续调查序列中解释；Ogden 等的 NCHS 数据简报则展示了官方统计报告在样本、年龄段和估计区间方面的规范写法[11-12]。WHO 的儿童青少年超重与肥胖指南进一步把监测、预防和干预联系起来，但指南本身并不替代具体调查数据的统计分析[4]。")
    add_body(doc, "方法上，复杂抽样调查分析通常需要同时处理抽样权重、分层和 PSU。Lumley、Lohr 以及 Heeringa 等人的著作都强调，权重主要影响总体估计，分层和聚类则直接影响方差[5,15-16]。若只把每条记录当作独立样本，用普通比例或普通回归生成很窄的置信区间，结论可能显得过于确定。缺失值方面，Little 和 Rubin 的理论提醒我们，是否插补不能脱离缺失机制和分析目的[17-18]；这也是本项目最终保留结局缺失、而不把一套 BMI 推导值当作真实标签的依据。")
    add_body(doc, "在大数据工程层面，Spark 的价值主要体现在对列式数据做批量读取、质量统计和行为分布汇总；MySQL 则更适合管理调查波次、字段字典和已验收统计结果。Spark 的统一引擎思想为这种批处理分工提供了工程背景[20]。ECharts 提供了看板所需的悬停、筛选和交互图形。项目没有把所有组件都用来“装饰”流程，而是根据数据用途分工：Parquet 负责可复现的研究资产，MySQL 负责结构化管理，Spark 负责批处理，Vue/ECharts 负责表达结果。")
    add_heading(doc, "1.3 项目目标与主要工作", 2)
    add_body(doc, "项目目标可以概括为四句话：把七期原始数据正确读出来；把清洗规则和数据质量证据留下来；用至少两种方法回答明确的分析问题；把结果做成可演示且能追溯到文件的看板。为避免目标过大，本项目不做个人健康诊断、不做因果推断，也不把 2026 年外推当成 CDC 官方预测。")
    add_table(doc, ["工作阶段", "核心任务", "主要产出"], [
        ["数据采集", "读取固定宽度 .dat 与 SAS 输入程序，核对官方字段", "data/raw、字段映射、来源审计"],
        ["数据预处理", "类型转换、缺失统计、非法值检查、保留溯源键", "data/processed、data/cleaned、质量报告"],
        ["存储管理", "Parquet 管理研究数据，MySQL 保存结构化副本，Spark 汇总", "schema.sql、导入/核验脚本、Spark 报告"],
        ["分析挖掘", "复杂抽样比例、Wald F、趋势、分类实验、2026 外推", "statistics、ml、forecast 报告"],
        ["可视化", "年度趋势、分组、质量、模型和外推页面", "Vue/ECharts 桌面端看板"],
    ], widths=[3.0, 7.0, 6.0])
    add_body(doc, "报告后续章节按照课程文件给出的顺序展开。每一章先说明为什么这样设计，再展示实际做了什么，最后指出结果可以支持什么判断、不能支持什么判断。这样写的好处是，读者可以沿着同一条链路从原始文件走到页面，而不是把代码、表格和截图分散成互不相干的材料。")

    # Chapter 2.
    chapter_break(doc)
    add_heading(doc, "第2章 需求分析与总体设计", 1)
    add_heading(doc, "2.1 业务需求分析", 2)
    add_body(doc, "本项目的使用者主要有三类。第一类是课程教师或答辩评审，他们需要快速看到数据来源、数据规模、方法选择和技术完成度；第二类是项目组成员，他们需要重新运行清洗、统计或预测流程，并能定位一张图使用了哪一份结果；第三类是普通浏览者，他们不需要查看每一条学生记录，但需要读懂某一年肥胖率、置信区间、分组差异和样本缺失。三类使用者对界面要求不同，因此系统没有把原始数据表直接塞进首页，而是用分层页面把概览、分组、质量、模型和方法分开。")
    add_body(doc, "业务功能分为五组。概览页面展示七期肥胖和超重趋势；人口、饮食、身体活动页面按年份查看分组加权率；质量页面显示每年记录数、结局缺失和抽样设计；模型页面呈现跨年份留出实验的指标；趋势外推页面只展示 2026 年探索性点估计及滚动回测。所有页面共用同一版统计结果文件，避免图表和文字来自不同运行批次。")
    add_heading(doc, "2.2 数据来源与规模说明", 2)
    add_body(doc, "数据来源为 CDC 全国 YRBS 多年度公开资料。每个波次包含一个固定宽度数据文件和一个 SAS Input Program，后者定义字段起始位置、宽度、类型和小数位。项目使用的年份、原始记录数和清洗后记录数如下。")
    add_table(doc, ["年份", "原始记录数", "清洗后记录数", "肥胖结局有效 n", "结局缺失率"], [
        ["2013", "13,583", "13,583", "12,579", "7.39%"], ["2015", "15,624", "15,624", "14,358", "8.10%"],
        ["2017", "14,765", "14,765", "13,146", "10.97%"], ["2019", "13,677", "13,677", "12,140", "11.24%"],
        ["2021", "17,232", "17,232", "14,896", "13.56%"], ["2023", "20,103", "20,103", "17,814", "11.39%"],
        ["2025", "10,710", "10,710", "9,759", "8.88%"], ["合计", "105,694", "105,694", "94,692", "—"],
    ], widths=[2.0, 3.2, 3.2, 3.2, 3.6])
    add_caption(doc, "表2-1  七期调查规模与肥胖结局样本")
    add_body(doc, "表中的“清洗后记录数”没有因为行为变量缺失而删行。正式肥胖率只使用该波次肥胖结局有效的记录，所以结局有效 n 比调查总记录数小。这个口径会在统计结果和看板中反复出现，目的在于让读者区分“数据集有多少行”和“某项估计真正使用了多少行”。")
    add_heading(doc, "2.3 系统总体架构设计", 2)
    add_body(doc, "项目采用分层结构。最底层是原始资料和官方指南；数据处理层负责解析、映射、质量检查和按年写入 Parquet；存储层包括研究数据资产和 MySQL 管理副本；分析层输出统计、模型和预测结果；展示层由 Flask API 和 Vue/ECharts 页面组成。每一层都有相对独立的文件入口，报告中的数字可以沿着结果文件回溯到代码和原始字段。")
    add_placeholder(doc, "图2-1 系统总体架构图", "建议补充一张横向流程图：CDC YRBS 原始数据 → SAS 字段解析 → 清洗 Parquet → MySQL/Spark → 统计与模型 → Flask API → Vue/ECharts 看板。图中应标出 data/raw、data/cleaned、reports/statistics、reports/ml、reports/forecast 等路径。")
    add_body(doc, "当前项目没有把中间小过程全部长期保存。需要复现时可以重新生成 processed 数据和临时分析结果；需要答辩和报告引用的统计 CSV、JSON、图表和模型报告则保留在 reports 目录。这样的目录策略既避免中间文件越来越多，也保留了能支撑结论的证据。")
    add_heading(doc, "2.4 技术路线与非功能要求", 2)
    add_table(doc, ["类别", "设计要求", "实现方式"], [
        ["可复现", "输入、脚本、结果和哈希可定位", "脚本固定年份清单；统计结果按文件保存；MySQL 记录导入哈希"],
        ["准确性", "保留抽样设计与原始代码，避免标签/目标泄漏", "每年独立使用 survey_weight、stratum、psu；模型只用观测结局"],
        ["可解释", "每张图有单位、样本量、置信区间和结论", "图下动态文本；页面提供方法和限制说明"],
        ["可维护", "中间过程不过度堆积，结果文件稳定", "按 data/raw、processed、cleaned、reports 分层"],
        ["安全", "密码不进入源代码、Notebook 和报告", "MYSQL_PASSWORD 只读环境变量"],
    ], widths=[2.5, 6.2, 6.5])
    add_body(doc, "课程要求鼓励使用 Spark、MySQL 等大数据组件，但技术选择仍要服务于问题。Spark 在本项目里承担七期 Parquet 的批量读取和质量汇总，不重新计算复杂抽样患病率；MySQL 作为结构化副本和管理查询库，不承担统计方法本身。这样的取舍比较克制，却更容易在答辩中解释每个组件为什么存在。")

    # Chapter 3.
    chapter_break(doc)
    add_heading(doc, "第3章 数据采集与预处理", 1)
    add_heading(doc, "3.1 数据采集方法", 2)
    add_body(doc, "项目没有直接用 Pandas 读取一个带表头的 CSV，而是先读取各年度官方 SAS Input Program。SAS 文件中的 @位置、字段宽度、$标记和小数位共同决定如何解释每一行字节。解析器以 latin1 读取原始文本，按固定宽度切片，再将空串、点号和 .A 等 SAS 缺失标记转换成缺失值。每条记录保留 survey_year 和 source_row，后者是原始文件中的行号，方便回查。")
    add_body(doc, "字段映射文件把跨年份题号变化和研究变量分开保存。例如，身高体重题号在 2025 年发生变化，但标准字段仍统一成 height_value 和 weight_value；QNPA0DAY 的英文标签也有容易误读的表述，项目最终按“过去 7 天中达标天数为 0”解释，而不是把它翻译成“至少有一天未达标”。这种处理把语义判断放在映射表和质量说明中，而不是散落在图表代码里。")
    add_code(doc, "FIELD_RE = re.compile(r'@\\s*(\\d+)\\s+([A-Za-z_]\\w*)\\s+(\\$?)(\\d+)(?:\\.(\\d*))?', re.I)\nraw = line[start:start + width].decode('latin1').strip()\nif not raw or raw == '.':\n    return None", "附录中的代码在正文只截取关键片段，完整实现见 scripts/prepare_yrbs.py")
    add_heading(doc, "3.2 数据清洗与转换", 2)
    add_body(doc, "清洗不是把所有字段都改成同一种数值格式。年龄、性别、年级和行为指标保留官方代码；BMI 百分位、身高、体重和调查权重保留连续数值；抽样设计字段保留整数或原始权重。展示时可以把代码 1/2 转成“是/否”，但数据库和清洗数据仍保存代码本身。这种“原始代码列 + 显示标签”的做法，在后续更换标签或复核官方定义时不会丢失信息。")
    add_body(doc, "清洗后的每个 Parquet 文件包含 32 列。数据记录数和 source_row 没有改变；增加的标签字段属于辅助展示，不能反过来覆盖原始码。对于身高体重，项目只执行官方单位和范围检查，不用 IQR 规则自动删除极端值。IQR 只能帮助发现值得复核的记录，不能直接证明一名学生的身高或体重无效。")
    add_figure(doc, FIG / "01_yrbs_data_cleaning" / "step03_missingness_heatmap.png", "图3-1 七期主要字段缺失率热力图", "缺失主要集中在行为、BMI 和结局相关字段，人口学和抽样设计字段相对完整；因此后续分析按主题保留不同分析样本，而不是对整张表做一次性删行。")
    add_figure(doc, FIG / "01_yrbs_data_cleaning" / "step04_numeric_distributions_by_year.png", "图3-2 连续变量按年份分布", "BMI 百分位、身高、体重和调查权重的分布随波次有差异，说明跨年比较不能只看未加权均值，也不能把权重当成普通特征做归一化。")
    add_heading(doc, "3.3 缺失、异常与重复处理", 2)
    add_body(doc, "项目把缺失处理分成三种情况。第一，结局缺失：肥胖或超重没有可用官方值时，从该结局的对应统计分析中排除，并在样本审计中记录排除数量。第二，解释变量缺失：在分组估计中按该解释变量可用情况确定样本，不把缺失自动当成“否”。第三，模型实验中的预测变量缺失：只在训练流水线中用众数填补，并加入缺失指示变量；测试年份不参与拟合。这样可以避免将插补出来的 BMI 再推导成测试集标签。")
    add_body(doc, "异常检查包括数值范围、代码集合和抽样设计有效性。BMI 百分位在 [0,100] 内，身高和体重为正，survey_weight 为有限正值，stratum 和 PSU 无缺失。重复检查使用 survey_year + source_row 作为稳定键；学生回答完全相同不代表同一份问卷，所以没有把重复答案当成重复记录删除。")
    add_figure(doc, FIG / "01_yrbs_data_cleaning" / "step05_outcome_code_frequency.png", "图3-3 肥胖与超重代码频数", "两个结局的官方代码主要由 1 和 2 构成，缺失单独保留；频数图的作用是检查编码结构，不把代码频数直接当作总体患病率。")
    add_figure(doc, FIG / "01_yrbs_data_cleaning" / "step06_survey_weight_distribution.png", "图3-4 调查权重分布", "权重跨年份范围不同，2023 年的分布尤其分散；这支持在每个波次单独使用权重、分层和 PSU，而不是把七期权重简单相加后计算平均值。")
    add_heading(doc, "3.4 数据质量评估", 2)
    add_body(doc, "七期清洗后记录数与原始记录数完全一致，总计 105,694 条。各年份的分层数分别为 13、13、16、16、16、16、14，PSU 数分别为 54、54、52、53、57、82、55，设计自由度为 41、41、36、37、41、73、41；有效权重均为正，无效权重数量为 0。肥胖结局缺失率从 2013 年的 7.39% 到 2021 年的 13.56% 之间变化，2025 年为 8.88%。")
    add_table(doc, ["质量项目", "核验结果", "处理决定"], [
        ["记录数", "105,694 条；各年清洗前后相同", "保留全部记录，source_row 作为溯源键"],
        ["缺失值", "结局和行为字段存在缺失，抽样设计字段无缺失", "结局按专题排除；模型预测变量在训练流程内处理"],
        ["非法代码", "未发现超出官方集合的代码", "不重编码，不用 0 代替缺失"],
        ["连续变量", "BMI 百分位和身高体重在合理范围", "报告候选异常，不用 IQR 自动删行"],
        ["设计变量", "权重有限且为正，stratum/PSU 完整", "每年独立用于复杂抽样方差估计"],
        ["跨年语义", "题号和标签有变化，存在用户指南文字/代码笔误", "保留原始字段，按指南和复算证据写限定"],
    ], widths=[3.0, 6.2, 6.0])
    add_body(doc, "2013 年用户指南的蔬菜指标存在一处 SAS 数组与题目文字不一致。项目用原始题目编码复算 QNVEG1，Q73—Q76 与官方派生值一致，而按 Q74—Q77 只得到部分匹配。因此报告不把自动关键词检索写成“所有官方派生变量已逐年独立重算”，而是把这条证据和边界明确记录下来。对课程设计来说，这个例子比一张“全部通过”的质量表更能说明数据清洗真正做了什么。")

    # Chapter 4.
    chapter_break(doc)
    add_heading(doc, "第4章 数据存储与管理", 1)
    add_heading(doc, "4.1 存储方案选型与理由", 2)
    add_body(doc, "项目采用 Parquet + MySQL + Spark 的组合。Parquet 是研究数据的主资产：按年份切分，列式读取方便，适合 Notebook、Pandas 和 Spark。MySQL 是管理副本：它可以用主键、外键和唯一约束约束波次、学生记录、字段字典和统计批次，适合 API 或审计查询。Spark 用于对七期 Parquet 做批量质量和行为分布汇总，体现课程要求中的大数据组件，但不承担复杂抽样估计。")
    add_body(doc, "这个方案没有把所有数据都塞进 MySQL，也没有把所有统计都改写成 Spark SQL。原因很直接：复杂抽样的方差估计需要按波次处理分层和 PSU，当前 Python 统计脚本更容易保持审计性；而 Spark 对列式记录数、缺失数和行为分布特别合适。不同组件各做一件擅长的事，运行链路反而更清楚。")
    add_heading(doc, "4.2 数据模型与表结构设计", 2)
    add_body(doc, "学生表的主键是 survey_year + source_row。由于 PSU 和 stratum 的编码空间按年份使用，年份必须进入主键和所有查询条件。学生表保留统一后的 18 个核心字段、抽样设计字段和导入批次号；代码字典单独维护年龄、性别、年级和行为标签。统计结果不从学生表临时 AVG，而是以 statistical_run 记录内容哈希，再将年度估计、趋势、分组检验和样本审计写入 stat_* 表。")
    add_placeholder(doc, "图4-1 MySQL E-R 图", "建议将 database/schema.sql 中的实体关系绘制为 E-R 图，至少包含 yrbs_survey、yrbs_student_record、data_import_batch、statistical_run、stat_yearly_prevalence、stat_association_estimate 和 forecast_experiment_result。")
    add_table(doc, ["表名", "主键", "核心内容", "用途"], [
        ["yrbs_survey", "survey_year", "来源文件、记录数、SHA-256", "波次元数据"],
        ["yrbs_student_record", "survey_year + source_row", "清洗代码、BMI、权重、stratum、PSU", "学生级查询与审计"],
        ["statistical_run", "statistical_run_id", "运行哈希、状态、方法摘要", "统计版本管理"],
        ["stat_yearly_prevalence", "run + year + outcome + series", "estimate、SE、CI、n、design df", "年度图表与 API"],
        ["stat_association_estimate", "run + year + topic + predictor + group", "分组率、CI、n", "人口/饮食/活动分组"],
        ["forecast_experiment_result", "forecast key + outcome + year", "点估计、模型、回测误差", "2026 探索性外推"],
    ], widths=[4.3, 4.2, 5.0, 2.8])
    add_caption(doc, "表4-1 主要数据表和结果表")
    add_heading(doc, "4.3 数据导入与管理操作", 2)
    add_body(doc, "导入脚本先执行 schema.sql，再按年份读取 cleaned Parquet。每个文件计算 SHA-256，成功导入后写入 data_import_batch；相同文件再次运行会跳过。统计结果则把多份 CSV、JSON 和验收报告的哈希组合成 statistical_run.run_key。只有统计子表和审计数据全部导入后，批次才标记为 accepted 并设为 active。")
    add_body(doc, "本机 MySQL 已完成一次真实导入。数据库中七期学生记录数分别为 13,583、15,624、14,765、13,677、17,232、20,103、10,710，合计 105,694；活动统计运行包含 28 条年度比例记录。scripts/verify_mysql.py 又将数据库中的年度 estimate、unweighted_n 与本地 CSV 对比，七年全部通过。这个核验只证明当前导入批次与本地成果一致，不把数据库本身当成统计方法的独立验证。")
    add_code(doc, "$env:MYSQL_PASSWORD = Read-Host 'MySQL password' -AsSecureString\nuv run python scripts/import_mysql.py\nuv run python scripts/verify_mysql.py", "数据库操作示例。密码只在当前终端环境变量中使用，不写入报告、Notebook 或仓库。")
    add_heading(doc, "4.4 Spark 批处理", 2)
    add_body(doc, "Spark 任务以 local[2] 读取七个 cleaned Parquet，缓存统一数据集后完成记录数、肥胖结局缺失、无效权重、分层数和 PSU 数汇总。行为变量采用长表方式合并，输出 data/gold/spark_behavior_distribution/behavior_distribution.parquet。此次运行耗时约 28 秒，输入记录 105,694，输入列 32，记录数核对一致，无效权重 0。")
    add_figure(doc, FIG / "03_yrbs_formal_statistical_analysis" / "step04_survey_design_audit.png", "图4-2 各年度抽样设计审计", "每个波次都保留了独立的分层和 PSU 结构；2023 年 PSU 数明显较多，不能把七期的 PSU 编码不加区分地拼接后当作一个联合抽样设计。")

    # Chapter 5.
    chapter_break(doc)
    add_heading(doc, "第5章 数据分析与挖掘", 1)
    add_heading(doc, "5.1 分析目标与方法选择", 2)
    add_body(doc, "分析部分没有从“先跑算法”开始，而是先写问题和假设。问题一是各波次肥胖和超重的总体比例怎样变化，零假设是年度线性变化为零；问题二是同一调查年份不同年龄、性别、年级、饮食和身体活动组的肥胖率是否相同，零假设是各组比例相等；问题三是只用可获得的行为和人口变量，能否在时间隔离下区分肥胖结局；问题四是如果只做探索性外推，简单的最新值基线和线性趋势哪一种在历史滚动回测中更稳。")
    add_table(doc, ["分析方法", "回答的问题", "主要指标", "假设/边界"], [
        ["复杂抽样比例", "每年肥胖/超重总体水平", "加权 estimate、95% CI、n、分母", "各年份独立推断"],
        ["设计 Wald F", "分组比例是否整体不同", "F、自由度、p、稀疏组", "同期关联，不是因果"],
        ["趋势诊断", "七期估计是否呈线性变化", "斜率、SE、p，二次项", "只有 7 个波次"],
        ["分类实验", "行为/人口变量的区分能力", "ROC-AUC、PR-AUC、Brier、P/R/F1", "研究性，不做个体诊断"],
        ["滚动外推", "2026 点估计的简单方法选择", "MAE、RMSE、点估计", "无可靠预测区间"],
    ], widths=[3.1, 5.1, 4.5, 3.6])
    add_heading(doc, "5.2 复杂抽样统计方法", 2)
    add_body(doc, "设第 y 年第 i 个学生的调查权重为 wᵢ，结局指示变量为 Iᵢ，分析样本为结局非缺失记录，则调查加权比例可写为：")
    add_code(doc, "p̂_y = Σᵢ wᵢ Iᵢ / Σᵢ wᵢ\n\nSE(p̂_y) 由分层 PSU 的 Taylor 线性化估计；95% CI 使用估计值、标准误和设计自由度。")
    add_body(doc, "实际实现按年份循环，将权重、stratum 和 PSU 一起传入比例和分组计算函数。对于分组比较，先对每个组得到加权率和区间，再用设计协方差构造 Wald F。结局缺失按专题排除，报告中同时保留 analyzed_unweighted_n。趋势分析以七个年度估计为输入，不把跨年 PSU 直接合并。")
    add_heading(doc, "5.3 年度趋势结果", 2)
    add_figure(doc, FIG / "03_yrbs_formal_statistical_analysis" / "step05_obesity_overweight_trends.png", "图5-1 肥胖率与超重率年度趋势", "肥胖粗率从 2013 年 13.69% 上升到 2021 年峰值 16.34%，2025 年为 14.39%；超重率从 16.57% 降到 13.32%。线性趋势斜率分别为每年 +0.187 和 −0.183 个百分点，p 值为 0.033 和 0.014，但七个波次不足以支撑对未来趋势的强断言。")
    add_table(doc, ["年份", "肥胖率", "肥胖 95% CI", "超重率", "超重 95% CI", "肥胖 n"], [
        ["2013", "13.69%", "12.56–14.82%", "16.57%", "15.42–17.73%", "12,579"],
        ["2015", "13.91%", "12.40–15.41%", "16.04%", "15.20–16.88%", "14,358"],
        ["2017", "14.78%", "13.77–15.79%", "15.63%", "14.68–16.58%", "13,146"],
        ["2019", "15.47%", "13.69–17.26%", "16.15%", "14.87–17.43%", "12,140"],
        ["2021", "16.34%", "15.07–17.61%", "16.02%", "15.21–16.83%", "14,896"],
        ["2023", "15.95%", "14.67–17.23%", "14.70%", "13.72–15.68%", "17,814"],
        ["2025", "14.39%", "12.55–16.24%", "13.32%", "12.09–14.55%", "9,759"],
    ], widths=[2.0, 2.4, 3.3, 2.4, 3.3, 2.7])
    add_caption(doc, "表5-1 各年度调查加权肥胖率与超重率")
    add_body(doc, "表5-1 的一个重要细节是 2025 年肥胖率低于 2021 和 2023 年，但区间较宽，部分变化不能只凭点估计排序。超重率的下降更连续，线性斜率为负；二次项诊断在肥胖和超重上均未达到 0.05 水平，说明没有足够证据把趋势说成稳定的弯曲轨迹。")
    add_figure(doc, FIG / "03_yrbs_formal_statistical_analysis" / "step09_standardized_trend_sensitivity.png", "图5-2 性别与年级标准化趋势敏感性分析", "标准化后肥胖斜率为 +0.169 个百分点/年、超重斜率为 −0.180 个百分点/年，方向与粗率一致；这说明主要趋势不完全由性别和年级构成变化造成，但仍不能排除调查条件和测量方式变化的影响。")
    add_heading(doc, "5.4 分组关联结果", 2)
    add_figure(doc, FIG / "03_yrbs_formal_statistical_analysis" / "step06_demographic_obesity_2025.png", "图5-3 2025 年人口特征与肥胖率", "2025 年性别总体 Wald F=50.669，p<0.001；年龄总体 F=2.825，p=0.037，稀疏的 12 岁及以下和 13 岁组没有进入检验；年级总体 F=1.785，p=0.165。图中的最高组与最低组是描述性差异，不能直接当作两两显著性结论。")
    add_figure(doc, FIG / "03_yrbs_formal_statistical_analysis" / "step07_diet_obesity_2025.png", "图5-4 2025 年饮食行为与肥胖率", "含糖汽水每日至少两次的总体检验 p=0.023，提示该指标的分组率存在统计差异；蔬菜相关指标的总体检验没有达到显著水平。饮食与肥胖是同一波次测量，结果只能写成关联。")
    add_figure(doc, FIG / "03_yrbs_formal_statistical_analysis" / "step08_activity_obesity_2025.png", "图5-5 2025 年身体活动与肥胖率", "每日体育课、过去 7 天均未达到 60 分钟活动和过去 7 天每天达到 60 分钟活动的总体检验分别约为 p=0.035、0.010 和小于 0.001。行为题的“是/否”按官方代码解释，不能把活动不足的“是”误读成活动达标。")
    add_body(doc, "分组结果的解释要结合三个层次。首先看估计值和置信区间，避免只看 p 值；其次看样本量和稀疏组排除，判断某个极端点是否稳定；最后明确这是同年横断面关联。项目没有对多重比较做自动显著性包装，页面也把未校正 p 值标明为探索性证据。")
    add_heading(doc, "5.5 分类模型实验", 2)
    add_body(doc, "分类实验的目标不是预测某个学生未来会不会肥胖，而是检验人口和行为特征在跨年份条件下有多强的区分能力。输入特征包括年龄、性别、年级、每日体育课、过去 7 天活动、含糖汽水和蔬菜指标；BMI、身高、体重、结局、权重、分层和 PSU 被排除。数据按年份切开：2013—2021 年训练，2023 年选择模型，最后用 2013—2023 年重训，在 2025 年真实观测结局上测试。模型选择和评价按预测建模的一般原则组织[7,9]，PR-AUC 同时参考类别不平衡下的评价建议[19]。")
    add_figure(doc, ROOT / "reports" / "ml" / "figures" / "model_evaluation.png", "图5-6 2025 年留出测试集 ROC 曲线", "2025 年留出样本为 9,759 人，调查加权 ROC-AUC=0.607，PR-AUC=0.195，Brier=0.121。0.5 阈值下精确率、召回率和 F1 均为 0，模型没有经过临床校准，不能作为个人风险工具。")
    add_table(doc, ["指标", "2025 留出结果", "解读"], [
        ["ROC-AUC", "0.607", "略高于随机区分，能力有限"], ["PR-AUC", "0.195", "受肥胖比例和类别不平衡影响，应结合基线理解"],
        ["Brier", "0.121", "概率误差的点估计，不含复杂抽样置信区间"], ["Precision / Recall / F1", "0 / 0 / 0", "0.5 阈值未检出正例，阈值不是临床规则"],
    ], widths=[4.0, 4.0, 7.0])
    add_caption(doc, "表5-2 分类模型留出评估")
    add_body(doc, "原版模型流程使用了混合年份的单套插补数据，并从补出的 BMI 推导缺失结局；这种做法让测试年份的信息通过插补进入训练或标签。新版实验放弃这个结果，直接以 data/cleaned 中的真实观测结局为标签，并把预测变量的填补放进训练流水线。指标下降或不够漂亮并不是失败，反而说明评估边界终于变得可信。")
    add_heading(doc, "5.6 2026 年探索性外推", 2)
    add_figure(doc, ROOT / "reports" / "forecast" / "figures" / "trend_forecast.png", "图5-7 基于七期调查粗率的 2026 年点外推", "滚动回测将最近观测值基线与普通线性趋势比较，肥胖基线 MAE=0.88 个百分点，线性趋势 MAE=1.02；超重基线 MAE=0.84，线性趋势 MAE=1.02。因此两项 2026 点估计都沿用 2025 年值，分别为 14.39% 和 13.32%。这不是对实际变化的保证。")
    add_body(doc, "预测脚本只使用年度加权率，不读取学生级插补数据。回测从前三个波次开始，依次预测 2019、2021、2023 和 2025；每次预测只使用更早波次。时间序列外推遵循“训练只用过去信息”的基本原则[8]。由于只有四个回测点，而且同一批点既用于选方法又用于报告误差，误差可能偏乐观。报告没有把历史率的置信区间当作预测区间，也没有伪造一个看起来很精确的 2026 区间。")
    add_heading(doc, "5.7 结果讨论", 2)
    add_body(doc, "把趋势和分组结果放在一起看，能得到一个比“肥胖率升了还是降了”更细的判断。肥胖率在 2021 年达到高点后回落，超重率在后期下降更明显；这两个现象的时间形状并不完全一致。2025 年男女性别差异和身体活动关联较突出，但观察到的差异可能同时包含行为、年龄结构、非应答和其他未测量因素。模型 AUC 只有 0.607，也提示仅凭这组问卷行为和人口变量很难获得稳定的个体区分能力。")
    add_body(doc, "因此，本项目更适合作为群体监测和数据工程示例，而不是临床筛查工具。它能说明如何从真实调查数据得到可解释的群体估计，并把不确定性放在图表和文字里；它不能回答某个学生未来的医学风险，也不能把横断面差异改写成“某行为导致肥胖”。")

    # Chapter 6.
    chapter_break(doc)
    add_heading(doc, "第6章 数据可视化", 1)
    add_heading(doc, "6.1 可视化设计方案", 2)
    add_body(doc, "看板的视觉结构采用左侧导航、顶部页面标题和中央内容区。首页先放四个关键数字：总记录数、最新肥胖率、最新超重率和最新肥胖分析样本；然后并列放肥胖与超重年度图。人口、饮食和身体活动页面按指标分成多个图块，每个图块都显示误差线和图后结论。质量页面用堆叠柱状图区分结局有效和缺失；模型页面把 AUC、PR-AUC、Brier 和阈值指标放在同一组；外推页面把历史点和 2026 虚线点明确区分。")
    add_body(doc, "课程要求至少六张图，其中至少两张交互式。当前页面超过这个数量：年度肥胖和超重各一张，人口特征三张，饮食四张，身体活动三张，质量一张，外推两张。年度页面可以切换粗率和性别年级标准化率；分组页面可以切换调查年份；悬停可以读取估计、置信区间和未加权样本量。图形使用实际调查年份，不用 smooth 曲线填补不存在的中间年份。")
    add_heading(doc, "6.2 关键图表展示与说明", 2)
    add_body(doc, "前面第五章已经放入主要统计图和图后结论，本节从界面使用角度再说明它们如何支持结论。年度图回答“什么时候变化”，分组图回答“谁的估计更高”，质量图回答“这些估计用了多少有效记录”，模型和预测图回答“探索性方法的能力和边界”。这样，图不是装饰，而是分析问题的可视化答案。")
    add_figure(doc, FIG / "03_yrbs_formal_statistical_analysis" / "step04_survey_design_audit.png", "图6-1 看板质量页使用的抽样设计审计素材", "页面没有把设计变量藏在后台，而是用分层数、PSU 数和缺失记录说明每个年度估计的基础不同。")
    add_figure(doc, FIG / "03_yrbs_formal_statistical_analysis" / "step05_obesity_overweight_trends.png", "图6-2 看板概览页使用的趋势素材", "交互页面将趋势曲线与数值卡片同时呈现，读者可以先看到全局，再通过悬停查看单年区间和样本量。")
    add_placeholder(doc, "图6-3 Web 看板首页截图", "建议补充最终答辩环境下的桌面截图，包含左侧导航、年度趋势、指标卡片和图下结论。截图应与报告中实际版本保持一致。")
    add_heading(doc, "6.3 可视化大屏与交互页面实现", 2)
    add_body(doc, "前端由 Vue 3、ECharts 和 Element Plus 构成，后端 Flask 提供 overview、trends、associations、quality、model 和 forecast 接口。接口只读取统计成果文件，避免在用户点击页面时临时重算复杂抽样方差。数据加载失败时页面显示错误提示；预测页只展示研究性外推，不提供个人预测表单。")
    add_body(doc, "图下结论使用当前接口数据即时生成。例如趋势结论会比较首末波次、寻找最高点并补充最新置信区间和样本量；分组结论会指出当前展示组的最高和最低点估计，同时说明总体 Wald 检验是否达到 0.05 水平；质量结论会汇总缺失总数、最高和最低缺失年份。文字不会把最高组与最低组的差异直接说成两两显著。")
    add_placeholder(doc, "图6-4 数据库 E-R 与页面接口对应关系", "可补一张带箭头的接口图：/api/overview、/api/trends、/api/associations、/api/quality、/api/model、/api/forecast 分别指向页面模块；数据库作为管理副本，不参与页面即时统计。")

    # Chapter 7.
    chapter_break(doc)
    add_heading(doc, "第7章 测试与结果讨论", 1)
    add_heading(doc, "7.1 数据与接口测试", 2)
    add_body(doc, "测试重点放在“结果是否能被重新核对”而不是只检查页面有没有返回 200。后端测试检查 overview 与 quality 的总记录数一致，趋势接口每年返回估计、置信区间和样本量，主题参数和年份参数非法时返回 400，个人预测接口返回 410。预测测试检查历史估计与年度统计文件一致，2026 返回两个点估计且没有虚构 interval_low/interval_high。")
    add_table(doc, ["测试项", "结果", "证据"], [
        ["原始解析与清洗行数", "通过，七期共 105,694", "scripts/prepare_yrbs.py；Notebook 00/01"],
        ["年度率一致性", "通过，14 条粗率与清洗数据权重重算一致", "tests/test_prevalence_consistency.py"],
        ["MySQL 记录对账", "通过，7 年记录和 28 条年度估计一致", "scripts/verify_mysql.py"],
        ["Spark 批处理", "通过，rows_match=true，invalid_weights=0", "reports/spark/spark_run_summary.json"],
        ["模型实验", "通过，真实结局、按年份隔离", "tests/test_model_research.py；model_report.md"],
        ["预测回测", "通过，只使用过去波次，4 个目标点", "tests/test_forecast.py"],
        ["前端桌面联调", "通过，趋势/分组/质量/外推页面无 JS 错误", "npm build；Playwright 页面检查"],
    ], widths=[4.5, 5.4, 5.6])
    add_caption(doc, "表7-1 项目测试与核验结果")
    add_heading(doc, "7.2 可复现性检查", 2)
    add_body(doc, "项目把 Notebook 作为带说明的过程记录，把 scripts 作为稳定的可重复入口。00—08 共九本 Notebook 均完成默认流程验证。清洗和正式统计 Notebook 默认把重算写入临时目录，不覆盖正式成果；Spark、分类模型和预测 Notebook 默认读取已有成果，只有显式设置 RUN_SPARK、RUN_TRAINING 或 RUN_FORECAST 才会更新输出。这样的默认值是有意设置的，因为课程答辩时不应因为打开一个 Notebook 就覆盖已有结果。")
    add_body(doc, "运行环境说明写入 README：Python 3.11、uv、Node.js、JDK 17、MySQL 8。Jupyter 需要安装项目内核，数据库密码使用环境变量。报告、图表和数据库核验分别保留在 document、reports 和 MySQL 中，缺失的架构图与页面截图在附录列为可替换位置。")
    add_heading(doc, "7.3 项目不足", 2)
    add_body(doc, "第一，七期数据的题目和样本环境并非完全相同。虽然项目保留了跨年映射、用户指南和局限说明，但仍有一些派生字段需要继续进行逐年原始题目复算。第二，复杂抽样统计使用的是当前脚本实现，尚未与 CDC 官方发布的每一张结果表逐项对照；报告把结果定位为课程项目中的可复核估计。第三，分类模型只有一个 2025 年留出波次，AUC 只有 0.607，不能支撑个体预测。第四，2026 外推只有四个滚动回测点，也没有经过验证的预测区间。")
    add_body(doc, "此外，报告中的架构图、部分页面截图和小组成员信息仍需要根据最终答辩材料补齐。项目目前优先保证数字、方法和代码的一致性，视觉材料可以在最后阶段替换，不应反过来为了让截图好看而改写统计结论。")

    # Chapter 8.
    chapter_break(doc)
    add_heading(doc, "第8章 总结与展望", 1)
    add_heading(doc, "8.1 项目总结", 2)
    add_body(doc, "本项目完成了一个从真实调查原始文件到 Web 看板的完整课程设计流程。数据层面，七期固定宽度文件被统一解析为 105,694 条记录，保留了原始行号、调查权重、分层和 PSU；清洗过程没有用一套补出的 BMI 覆盖真实结局，也没有把所有缺失值简单改成 0。存储层面，Parquet、MySQL 和 Spark 分别承担研究资产、结构化管理和批处理任务，本机数据库导入后已完成记录和年度结果对账。")
    add_body(doc, "分析层面，复杂抽样比例、设计 Wald F、趋势诊断、分类实验和滚动外推回答了不同问题。肥胖率 2021 年达到七期最高点，2025 年回落；超重率总体下降更明显。2025 年性别、年龄、含糖汽水和身体活动分组出现不同程度的关联，但这些结果属于同期群体比较。分类模型表现有限，2026 年外推选择了最近观测值基线，报告中保留了这个选择的回测证据和限制。")
    add_body(doc, "可视化层面，桌面端看板超过课程要求的六张图，图表、结论和样本信息放在同一个页面结构中。项目最后没有留下一个看起来很强却无法解释的“智能预测按钮”，而是把不能支持的个人判断从系统中移除。对这份课程设计来说，承认方法边界和把证据链做清楚，比单纯堆更多模型更有价值。")
    add_heading(doc, "8.2 后续工作", 2)
    add_body(doc, "下一步可以沿三个方向推进。第一，按各年度用户指南逐题复算更多派生指标，尤其是饮食和身体活动变量，并把复算结果与官方变量逐年比对。第二，在获得更多可比波次或更细的调查设计信息后，评估时间趋势的更稳健模型，并把预测不确定性纳入正式评估。第三，补齐系统架构图、最终页面截图、PPT 和小组分工表，按答辩场景准备一次从原始文件到看板的离线演示。")
    add_body(doc, "如果项目继续扩展，模型方向可以从“个体肥胖预测”转向“群体率估计和分组监测”，更符合 YRBS 的设计目的。数据工程方面可增加版本化数据清单和自动化 CI，确保每次更新统计文件时同时更新图表和数据库批次。")

    # References.
    chapter_break(doc)
    add_heading(doc, "参考文献", 1)
    refs = [
        "[1] Centers for Disease Control and Prevention. Youth Risk Behavior Survey Data Summary & Trends Report: 2013–2023[R]. Atlanta: CDC, 2024. https://www.cdc.gov/healthyyouth/data/yrbs/index.htm",
        "[2] Jones S E, Ethier K A, Hertz M, et al. Youth Risk Behavior Surveillance—United States, 2021[J]. MMWR Surveillance Summaries, 2023, 72(1): 1–99. DOI: 10.15585/mmwr.su7201a1. https://www.cdc.gov/mmwr/volumes/72/ss/ss7201a1.htm",
        "[3] Centers for Disease Control and Prevention. 2023 YRBS Data Users’ Guide[R]. Atlanta: CDC, 2024. https://www.cdc.gov/healthyyouth/data/yrbs/data.htm",
        "[4] World Health Organization. WHO guideline on the prevention of overweight and obesity in children and adolescents[R]. Geneva: WHO, 2022. https://www.who.int/publications/",
        "[5] Lohr S L. Sampling: Design and Analysis[M]. 3rd ed. Boca Raton: Chapman & Hall/CRC, 2021. DOI: 10.1201/9780429298899.",
        "[6] Zimmer S, Powell R, Velásquez M. Exploring Complex Survey Data Analysis Using R[M]. Boca Raton: Chapman & Hall/CRC, 2024. DOI: 10.1201/9781003305996.",
        "[7] James G, Witten D, Hastie T, et al. An Introduction to Statistical Learning: With Applications in Python[M]. 2nd ed. New York: Springer, 2023. DOI: 10.1007/978-1-0716-1418-1.",
        "[8] Hyndman R J, Athanasopoulos G. Forecasting: Principles and Practice[M]. 3rd ed. Melbourne: OTexts, 2021. https://otexts.com/fpp3/",
        "[9] Molnar C. Interpretable Machine Learning[M/OL]. 2nd ed., 2022. https://christophm.github.io/interpretable-ml-book/",
        "[10] Kidwell K M, Milligan K, Deyo A, et al. Emotional eating prevalence and correlates in adolescents in the United States[J]. Childhood Obesity, 2024, 20(4): 278–287. DOI: 10.1089/chi.2023.0184.",
        "[11] Skinner A C, Ravanbakht S N, Skelton J A, et al. Prevalence of obesity and severe obesity in US children, 1999–2016[J]. Pediatrics, 2018, 141(3): e20173459. DOI: 10.1542/peds.2017-3459.",
        "[12] Ogden C L, Carroll M D, Fryar C D, Flegal K M. Prevalence of obesity among adults and youth: United States, 2011–2014[R]. NCHS Data Brief, 2015(219): 1–8. https://www.cdc.gov/nchs/products/databriefs/db219.htm",
        "[13] Kann L, McManus T, Harris W A, et al. Youth Risk Behavior Surveillance—United States, 2019[J]. MMWR Surveillance Summaries, 2020, 69(1): 1–83. DOI: 10.15585/mmwr.su6901a1. https://www.cdc.gov/mmwr/volumes/69/ss/ss6901a1.htm",
        "[14] Kann L, McManus T, Harris W A, et al. Youth Risk Behavior Surveillance—United States, 2017[J]. MMWR Surveillance Summaries, 2018, 67(8): 1–114. DOI: 10.15585/mmwr.ss6708a1.",
        "[15] Lumley T. Complex Surveys: A Guide to Analysis Using R[M]. Hoboken: Wiley, 2010. DOI: 10.1002/9780470580066.",
        "[16] Heeringa S G, West B T, Berglund P A. Applied Survey Data Analysis[M]. 2nd ed. Boca Raton: Chapman & Hall/CRC, 2017. DOI: 10.1201/9781315153278.",
        "[17] Little R J A, Rubin D B. Statistical Analysis with Missing Data[M]. 3rd ed. Hoboken: Wiley, 2019. DOI: 10.1002/9781119482260.",
        "[18] van Buuren S, Groothuis-Oudshoorn K. mice: Multivariate imputation by chained equations in R[J]. Journal of Statistical Software, 2011, 45(3): 1–67. DOI: 10.18637/jss.v045.i03.",
        "[19] Saito T, Rehmsmeier M. The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets[J]. PLoS ONE, 2015, 10(3): e0118432. DOI: 10.1371/journal.pone.0118432.",
        "[20] Zaharia M, Xin R S, Wendell P, et al. Apache Spark: A unified engine for big data processing[J]. Communications of the ACM, 2016, 59(11): 56–65. DOI: 10.1145/2934664.",
    ]
    for ref in refs:
        add_body(doc, ref, first_line=False, space_after=5)
    add_body(doc, "说明：文献条目优先采用 DOI 或 CDC、WHO、OTexts 官方链接。近五年条目包括 CDC 2024、Jones 等 2023、WHO 2022、Lohr 2021、Zimmer 等 2024、James 等 2023、Hyndman 2021、Molnar 2022 和 Kidwell 等 2024，满足课程对近五年文献比例的要求。", first_line=False)

    # Appendix A.
    chapter_break(doc)
    add_heading(doc, "附录A 小组分工与工作量说明", 1)
    add_body(doc, "以下表格保留为可修改模板。请根据真实参与情况填写姓名、工作内容、工作量和签名；报告不代替本人签字，也不虚构分工。课程要求工作量合计 100%，组员之间差距不宜超过 15 个百分点。")
    add_table(doc, ["成员", "角色", "主要工作", "工作量比例", "本人签名"], [
        ["________________", "项目组长", "需求、总体架构、进度与统稿", "____%", "________________"],
        ["________________", "数据工程师", "原始数据解析、清洗、存储导入", "____%", "________________"],
        ["________________", "分析工程师", "复杂抽样统计、模型、预测", "____%", "________________"],
        ["________________", "可视化与前端", "Vue/ECharts 页面、截图、PPT", "____%", "________________"],
        ["________________", "文档与答辩", "报告章节、演示、现场讲解", "____%", "________________"],
    ], widths=[3.1, 3.0, 6.2, 2.2, 3.0])
    add_caption(doc, "表A-1 小组分工与工作量表")
    add_body(doc, "填写时建议把每个人可以独立讲解的代码和页面写清楚。例如数据工程师应能解释固定宽度字段如何解码，分析工程师应能解释 survey_weight、stratum 和 PSU 的作用，可视化成员应能说明一张图的数据来源和图下结论如何生成。")

    # Appendix B.
    chapter_break(doc)
    add_heading(doc, "附录B 核心代码清单", 1)
    add_table(doc, ["代码文件", "作用", "对应章节"], [
        ["scripts/audit_yrbs.py", "原始文件行数、字段存在性、缺失和文件哈希审计", "第3章"],
        ["scripts/prepare_yrbs.py", "解析 SAS 固定宽度字段，统一输出按年 Parquet", "第3章"],
        ["notebooks/01_yrbs_data_cleaning.ipynb", "清洗规则、缺失、异常、质量前后对比", "第3章"],
        ["scripts/run_spark_analysis.py", "Spark 读取七期数据并生成质量/行为分布", "第4章"],
        ["scripts/import_mysql.py", "建表、幂等导入学生数据、统计和结果", "第4章"],
        ["scripts/verify_mysql.py", "对账 MySQL 与本地记录、年度率和预测", "第4/7章"],
        ["notebooks/03_yrbs_formal_statistical_analysis.ipynb", "复杂抽样比例、趋势、Wald F", "第5章"],
        ["scripts/train_obesity_models.py", "时间隔离的分类实验和留出评估", "第5章"],
        ["scripts/forecast_trends.py", "2026 点外推和四次滚动回测", "第5章"],
        ["backend/app.py", "读取统计、质量、模型和预测结果的 API", "第6章"],
        ["frontend/src/App.vue", "页面状态、图表配置和图下解读", "第6章"],
    ], widths=[5.2, 8.2, 2.6])
    add_caption(doc, "表B-1 核心代码与报告章节对应关系")
    add_code(doc, "client.get('/trends', { params: { outcome, series } })\nclient.get('/associations', { params: { topic, year } })\nclient.get('/forecast?basis=all')", "前端只读取已经生成的结果接口，不在浏览器端重新计算复杂抽样统计。")
    add_code(doc, "for year in YEARS:\n    frame = select_obesity_fields(harmonize_fields(year, raw_dir, mapping), mapping)\n    frame.to_parquet(out_dir / f'yrbs_{year}.parquet', index=False)", "按年处理和保存，保留调查年份边界。")
    add_code(doc, "train = data.loc[data.survey_year.isin(TRAIN_YEARS)]\nvalidation = data.loc[data.survey_year.eq(VALIDATION_YEAR)]\ntest = data.loc[data.survey_year.eq(TEST_YEAR)]", "分类实验先按年份切分，再在训练流水线内拟合预测变量的缺失处理。")
    add_code(doc, "best = min(scores.to_dict('records'), key=lambda row: (row['mae'], row['rmse']))\nestimate = predict(years, values, 2026, best['model_name'])", "趋势外推用滚动回测选择最近观测值基线或线性趋势。")

    # Appendix C.
    chapter_break(doc)
    add_heading(doc, "附录C 可替换图表清单", 1)
    add_body(doc, "以下位置用于在最终提交前替换为更清晰的系统截图或补充图。已有统计图已经嵌入正文；占位项不会改变数据结论，只是为排版和答辩材料留出位置。")
    add_table(doc, ["编号", "建议内容", "当前状态", "替换文件/来源"], [
        ["C-1", "系统总体架构图", "占位", "建议从 data/raw → processing → storage → analysis → API → frontend 绘制"],
        ["C-2", "MySQL E-R 图", "占位", "根据 database/schema.sql 和 document/mysql_database_design.md 绘制"],
        ["C-3", "Web 看板首页截图", "占位", "从最终运行的 http://127.0.0.1:5173 截图"],
        ["C-4", "数据清洗前后对比综合图", "占位", "可将七期记录、缺失、非法代码、权重和重复汇总成一张图"],
        ["C-5", "MySQL 导入核验截图", "占位", "补充 verify_mysql.py 输出或数据库客户端结果"],
    ], widths=[2.0, 5.0, 3.0, 6.0])
    add_caption(doc, "表C-1 报告最终提交前的图表替换清单")
    add_body(doc, "文档生成时的页面数量以 Word 实际分页为准；本稿采用 A4 页面、规定边距、宋体小四和 1.5 倍行距，并通过插入图表、表格和代码片段形成完整正文。打开 Word 后可以更新目录、替换占位图、填写小组信息，并按指导教师要求调整封面字段。", first_line=False)

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
