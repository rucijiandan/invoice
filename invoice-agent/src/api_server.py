from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
import io
import tempfile
import os
import uuid
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from pydantic import BaseModel, field_validator
import pdfplumber
from docx import Document
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有来源
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 数据模型
class InvoiceInfo(BaseModel):
    file_name: str
    seller: str
    amount: float
    date: str
    purpose: str
    invoice_type: str = "普票"
    invoice_number: str

    @field_validator('purpose')
    @classmethod
    def validate_purpose(cls, v):
        valid_purposes = ["地铁", "火车票", "打车", "餐费", "住宿"]
        if v and v not in valid_purposes:
            print(f"⚠️  警告：用途'{v}'不在允许的类别中，系统会尝试修正")
        return v

# 配置
class Config:
    # 可以根据需要配置不同的LLM API
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
    MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4o-mini")

# 文件内容提取
def extract_text_from_pdf(file_path: str) -> str:
    """从PDF文件中提取文本"""
    text = ""
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text += page.extract_text() + "\n"
        print(f"  ✅ PDF文本提取成功，共 {len(text)} 个字符")
    except Exception as e:
        print(f"  ❌ PDF提取失败: {e}")
    return text

async def extract_text_from_docx(file_path: str, model_url: str = "", api_key: str = "") -> str:
    """从Word文档中提取图片内容"""
    try:
        import zipfile
        from PIL import Image as PILImage
        from io import BytesIO

        # DOCX文件实际上是ZIP压缩包
        with zipfile.ZipFile(file_path, 'r') as docx_zip:
            # 获取所有图片文件（位于word/media/目录下）
            all_files = docx_zip.namelist()
            image_files = [f for f in all_files if f.startswith('word/media/') and not f.endswith('/')]

            if not image_files:
                print("  ℹ️  未在文档中发现图片")
                return ""

            # 提取第一张图片
            image_file = image_files[0]
            image_data = docx_zip.read(image_file)

            # 保存为PNG格式
            temp_dir = os.path.dirname(file_path)
            image_path = os.path.join(temp_dir, f"temp_invoice_image_{uuid.uuid4().hex}.png")

            img = PILImage.open(BytesIO(image_data))
            img.save(image_path, 'PNG')

            # 使用大模型识别图片
            print(f"  🤖 正在识别发票图片...")
            image_text = await extract_text_from_image(image_path, model_url, api_key)

            # 删除临时图片文件
            os.remove(image_path)

            return image_text

    except Exception as e:
        import traceback
        print(f"  ❌ Word图片提取失败: {e}")
        print(f"  🔍 错误详情: {traceback.format_exc()}")
    return ""

import base64

async def extract_text_from_image(file_path: str, model_url: str = "", api_key: str = "") -> str:
    """从图片文件中提取文本"""
    try:
        import httpx

        # 读取图片文件并转换为base64
        with open(file_path, "rb") as f:
            image_data = f.read()
            base64_image = base64.b64encode(image_data).decode('utf-8')

        # 使用前端传入的配置，如果没有则使用默认配置
        openai_api_key = api_key if api_key else Config.OPENAI_API_KEY
        openai_api_base = model_url if model_url else Config.OPENAI_API_BASE

        # 构建API请求
        headers = {
            "Content-Type": "application/json",
        }
        if openai_api_key:
            headers["Authorization"] = f"Bearer {openai_api_key}"

        # 调用大模型API
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                openai_api_base + "/chat/completions",
                headers=headers,
                json={
                    "model": Config.MODEL_NAME,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "请提取这张发票图片中的所有文本信息，包括：卖方抬头、金额、开票日期、用途、发票类型、发票号等所有可见的文本内容。"
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/jpeg;base64,{base64_image}"
                                    }
                                }
                            ]
                        }
                    ],
                    "max_tokens": 1000
                }
            )

            if response.status_code == 200:
                result = response.json()
                text = result.get("choices", [{}])[0].get("message", {}).get("content", "")
                print(f"  ✅ 图片文本提取成功，共 {len(text)} 个字符")
                return text
            else:
                print(f"  ❌ API调用失败: {response.status_code} - {response.text}")
                return ""

    except Exception as e:
        print(f"  ❌ 图片提取失败: {e}")
        return ""

# 使用LLM提取发票信息
async def extract_invoice_info(text: str, file_name: str, model_url: str = "", api_key: str = "") -> InvoiceInfo:
    """使用LLM从文本中提取发票信息"""
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.output_parsers import PydanticOutputParser

        # 创建输出解析器
        parser = PydanticOutputParser(pydantic_object=InvoiceInfo)

        # 创建提示模板
        prompt = ChatPromptTemplate.from_messages([
            ("system", "你是一个专业的发票信息提取助手。请从给定的文本中提取发票信息，并按照指定的JSON格式返回。"),
            ("user", """请从以下文本中提取发票信息：
文件名: {file_name}
文本内容:
{text}

请提取以下信息：
- 卖方抬头 (seller)
- 金额 (amount, 数字格式)
- 开票日期 (date, 格式为 YYYY-MM-DD)
- 用途 (purpose)：必须归类为以下5个类别之一：地铁、火车票、打车、餐费、住宿
- 发票类型 (invoice_type, 默认为"普票")
- 发票号 (invoice_number)

重要提示：请根据发票内容和金额，智能判断发票的用途，并从"地铁、火车票、打车、餐费、住宿"这5个类别中选择最合适的一个。如果无法确定，请根据发票内容中的关键词（如"餐饮"、"住宿"、"交通"等）进行判断。

{format_instructions}
""")
        ])

        # 使用前端传入的配置，如果没有则使用默认配置
        openai_api_key = api_key if api_key else Config.OPENAI_API_KEY
        openai_api_base = model_url if model_url else Config.OPENAI_API_BASE

        # 创建LLM
        llm = ChatOpenAI(
            model=Config.MODEL_NAME,
            api_key=openai_api_key,
            base_url=openai_api_base,
            temperature=0.0,
        )

        # 构建链
        chain = prompt | llm | parser

        # 执行提取
        result = await chain.ainvoke({
            "file_name": file_name,
            "text": text,
            "format_instructions": parser.get_format_instructions(),
        })

        # 打印识别到的发票信息
        print("\n" + "="*60)
        print(f"✅ 发票信息提取成功 - 文件名: {file_name}")
        print("="*60)
        print(f"📋 卖方抬头: {result.seller}")
        print(f"💰 金额: ¥{result.amount}")
        print(f"📅 开票日期: {result.date}")
        print(f"🏷️  用途: {result.purpose}")
        print(f"📄 发票类型: {result.invoice_type}")
        print(f"🔢 发票号: {result.invoice_number}")
        print("="*60 + "\n")

        return result

    except Exception as e:
        print(f"LLM提取失败: {e}")
        # 返回默认值
        return InvoiceInfo(
            file_name=file_name,
            seller="提取失败",
            amount=0.0,
            date="",
            purpose="",
            invoice_type="普票",
            invoice_number=""
        )

# 生成Excel文件
def generate_excel(invoices: List[InvoiceInfo]) -> bytes:
    """生成Excel文件"""
    wb = Workbook()
    ws = wb.active
    ws.title = "发票信息"

    # 定义表头
    headers = ["序号", "文件名", "卖方抬头", "发票号", "开票日期", "发票类型", "用途", "金额"]
    
    # 设置表头样式
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")

    # 写入表头
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # 按用途分组
    purpose_groups = {}
    for invoice in invoices:
        if invoice.purpose not in purpose_groups:
            purpose_groups[invoice.purpose] = []
        purpose_groups[invoice.purpose].append(invoice)

    # 写入数据
    row_num = 2
    total_amount = 0.0

    for purpose in purpose_groups:
        # 写入该用途的所有发票
        for invoice in purpose_groups[purpose]:
            ws.cell(row=row_num, column=1, value=row_num - 1)
            ws.cell(row=row_num, column=2, value=invoice.file_name)
            ws.cell(row=row_num, column=3, value=invoice.seller)
            ws.cell(row=row_num, column=4, value=invoice.invoice_number)
            ws.cell(row=row_num, column=5, value=invoice.date)
            ws.cell(row=row_num, column=6, value=invoice.invoice_type)
            ws.cell(row=row_num, column=7, value=invoice.purpose)
            ws.cell(row=row_num, column=8, value=invoice.amount)
            
            total_amount += invoice.amount
            row_num += 1

        # 写入该用途的合计
        subtotal = sum(inv.amount for inv in purpose_groups[purpose])
        ws.cell(row=row_num, column=6, value=f"{purpose}合计:")
        ws.cell(row=row_num, column=8, value=subtotal)
        
        # 设置合计行的样式
        for col in range(1, 9):
            cell = ws.cell(row=row_num, column=col)
            cell.font = Font(bold=True)
            if col == 8:
                cell.fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
        
        row_num += 1
        row_num += 1  # 空一行

    # 写入总合计
    ws.cell(row=row_num, column=6, value="总计:")
    ws.cell(row=row_num, column=8, value=total_amount)
    
    # 设置总合计行的样式
    for col in range(1, 9):
        cell = ws.cell(row=row_num, column=col)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        cell.alignment = Alignment(horizontal="right", vertical="center")

    # 调整列宽
    column_widths = [6, 20, 25, 15, 12, 10, 15, 12]
    for col, width in enumerate(column_widths, start=1):
        ws.column_dimensions[chr(64 + col)].width = width

    # 保存到内存
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output.read()

# API端点
@app.post("/api/process-invoices")
async def process_invoices(
    files: List[UploadFile] = File(...),
    model_url: str = Form(None),
    api_key: str = Form(None)
):
    """处理发票文件并生成Excel"""
    print(f"\n🚀 开始处理发票文件，共 {len(files)} 个文件")

    # 打印前端传入的配置信息
    if model_url or api_key:
        print(f"📝 使用前端配置:")
        if model_url:
            print(f"  - API URL: {model_url}")
        if api_key:
            print(f"  - API Key: {api_key[:10]}...{api_key[-4:] if len(api_key) > 14 else api_key}")
    else:
        print(f"📝 使用后端默认配置 (Config类)")

    invoices = []

    # 使用临时目录处理文件
    with tempfile.TemporaryDirectory() as temp_dir:
        for idx, file in enumerate(files, 1):
            print(f"\n📂 处理文件 {idx}/{len(files)}: {file.filename}")
            file_path = os.path.join(temp_dir, file.filename)

            # 保存上传的文件
            with open(file_path, "wb") as f:
                content = await file.read()
                f.write(content)

            # 根据文件类型提取文本
            text = ""
            file_ext = file.filename.lower().split('.')[-1] if '.' in file.filename else ''

            if file_ext == 'pdf':
                print("  📄 文件类型: PDF")
                text = extract_text_from_pdf(file_path)
            elif file_ext in ('doc', 'docx'):
                print("  📝 文件类型: Word")
                text = await extract_text_from_docx(file_path, model_url, api_key)
            elif file_ext in ('jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp'):
                print("  🖼️  文件类型: 图片")
                text = await extract_text_from_image(file_path, model_url, api_key)

            # 如果有文本内容，使用LLM提取发票信息
            if text.strip():
                invoice_info = await extract_invoice_info(text, file.filename, model_url, api_key)
                invoices.append(invoice_info)
            else:
                print(f"  ⚠️  文件内容为空，跳过处理\n")
    
    # 生成Excel文件
    if invoices:
        print(f"\n📊 开始生成Excel报表，共 {len(invoices)} 条发票信息")
        print(f"💰 总金额: ¥{sum(inv.amount for inv in invoices)}\n")
        excel_data = generate_excel(invoices)
        print(f"✅ Excel报表生成成功！\n")
        return Response(
            content=excel_data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=invoices.xlsx"}
        )
    else:
        print(f"\n⚠️  没有提取到有效的发票信息\n")
        raise HTTPException(status_code=400, detail="没有提取到有效的发票信息")

@app.get("/")
async def root():
    return {"message": "发票识别系统API"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
