<template>
  <div id="app">
    <div class="container">
      <header class="header">
        <h1>📄 发票识别系统</h1>
        <p class="subtitle">上传发票文件，自动提取信息并生成Excel报表</p>
      </header>

      <div class="config-section">
        <div class="config-title">🤖 大模型配置</div>
        <div class="config-item">
          <label for="modelApiUrl">API URL：</label>
          <div class="config-input-wrapper">
            <input id="modelApiUrl" v-model="config.modelApiUrl" type="text" placeholder="请输入大模型API URL"
              class="config-input">
            <span class="config-hint">用于文件内容提取</span>
          </div>
        </div>
        <div class="config-item">
          <label for="apiKey">API Key：</label>
          <div class="config-input-wrapper">
            <input id="apiKey" v-model="config.apiKey" type="password" placeholder="输入API密钥（可选）" class="config-input">
            <span class="config-hint">如果需要API密钥请填写，否则留空</span>
          </div>
        </div>
      </div>

      <FileUpload @files-selected="handleFilesSelected" />

      <FileList :files="files" @remove="removeFile" />

      <div v-if="files.length > 0" class="action-bar">
        <button @click="processFiles" :disabled="processing" class="process-button" :class="{ 'disabled': processing }">
          {{ processing ? '处理中...' : '生成Excel报表' }}
        </button>
      </div>

      <div v-if="error" class="error-message">
        {{ error }}
      </div>

      <div v-if="excelBlob" class="success-message">
        <span>✅ 发票识别完成！</span>
        <button @click="downloadExcel" class="download-button">下载Excel报表</button>
      </div>

      <div v-if="excelData" class="excel-preview">
        <h3>📊 发票报表预览</h3>
        <div class="table-container">
          <table class="excel-table">
            <thead>
              <tr v-if="excelData.length > 0">
                <th v-for="(cell, colIndex) in excelData[0]" :key="colIndex">{{ cell }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, rowIdx) in excelData.slice(1)" :key="rowIdx">
                <td v-for="(cell, colIndex) in row" :key="colIndex"
                  :class="{ 'subtotal-row': isSubtotalCell(cell), 'total-row': isTotalCell(cell) }">
                  {{ cell }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue';
import FileUpload from './components/FileUpload.vue';
import FileList from './components/FileList.vue';
import { uploadAndProcess } from './api.js';
import * as XLSX from 'xlsx';

const files = ref([]);
const processing = ref(false);
const error = ref('');
const excelBlob = ref(null);
const excelData = ref(null);
const config = ref({
  modelApiUrl: localStorage.getItem('modelApiUrl') || '',
  apiKey: localStorage.getItem('apiKey') || '',
});

const handleFilesSelected = (newFiles) => {
  const existingNames = files.value.map(f => f.name);
  newFiles.forEach(file => {
    if (!existingNames.includes(file.name)) {
      files.value.push({
        id: Date.now() + Math.random().toString(36).substring(2, 11),
        file,
        name: file.name,
        size: file.size,
        type: file.type,
      });
    }
  });
  saveConfig();
};

const removeFile = (fileId) => {
  files.value = files.value.filter(f => f.id !== fileId);
};

const processFiles = async () => {
  if (processing.value) return;

  processing.value = true;
  error.value = '';

  try {
    // 准备表单数据发送到后端
    const formData = new FormData();

    files.value.forEach(fileItem => {
      formData.append('files', fileItem.file);
    });

    // 添加大模型配置
    formData.append('model_url', config.value.modelApiUrl);
    formData.append('api_key', config.value.apiKey || '');

    // 发送到后端处理
    const response = await uploadAndProcess(formData);

    // 保存Excel文件以供手动下载
    excelBlob.value = response.data;

    // 解析Excel数据以供显示
    await parseExcelData(response.data);

  } catch (err) {
    console.error('处理失败:', err);
    error.value = err.message || '处理失败，请重试';
  } finally {
    processing.value = false;
  }
};

const saveConfig = () => {
  localStorage.setItem('modelApiUrl', config.value.modelApiUrl);
  localStorage.setItem('apiKey', config.value.apiKey);
};

const downloadExcel = () => {
  if (!excelBlob.value) return;

  const blob = new Blob([excelBlob.value], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  });

  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `发票报表_${new Date().toISOString().slice(0, 10)}.xlsx`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(url);
};

const parseExcelData = async (data) => {
  try {
    console.log('开始解析Excel，数据类型:', typeof data, data instanceof ArrayBuffer, data instanceof Blob);

    // 将数据转换为ArrayBuffer
    let arrayBuffer;
    if (data instanceof ArrayBuffer) {
      arrayBuffer = data;
    } else if (data instanceof Blob) {
      console.log('将Blob转换为ArrayBuffer，大小:', data.size);
      arrayBuffer = await data.arrayBuffer();
      console.log('ArrayBuffer转换完成，大小:', arrayBuffer.byteLength);
    } else {
      console.log('数据不是ArrayBuffer或Blob，尝试直接使用');
      arrayBuffer = data;
    }

    console.log('开始读取Excel文件...');
    const workbook = XLSX.read(arrayBuffer, { type: 'array' });
    console.log('Excel读取成功，工作表数量:', workbook.SheetNames.length);

    const firstSheetName = workbook.SheetNames[0];
    const worksheet = workbook.Sheets[firstSheetName];
    const jsonData = XLSX.utils.sheet_to_json(worksheet, { header: 1 });
    console.log('Excel解析成功，数据行数:', jsonData.length);
    excelData.value = jsonData;
  } catch (err) {
    console.error('解析Excel失败:', err);
    console.error('数据类型:', typeof data, data instanceof ArrayBuffer, data instanceof Blob);
    console.error('数据详情:', data);
  }
};

const isSubtotalCell = (cell) => {
  if (!cell || typeof cell !== 'string') return false;
  return cell.includes('合计') && !cell.includes('总计');
};

const isTotalCell = (cell) => {
  if (!cell || typeof cell !== 'string') return false;
  return cell.includes('总计');
};
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  min-height: 100vh;
  padding: 30px;
  overflow-x: hidden;
}

#app {
  max-width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
  width: 100%;
}

.container {
  background-color: white;
  border-radius: 12px;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.1);
  padding: 30px 80px;
  flex-shrink: 0;
  width: 100%;
}

.header {
  text-align: center;
  margin-bottom: 30px;
}

.header h1 {
  font-size: 32px;
  color: #1f2937;
  margin-bottom: 8px;
}

.subtitle {
  color: #6b7280;
  font-size: 16px;
}

.config-section {
  background-color: #f9fafb;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 30px;
  margin-bottom: 24px;
}

.config-title {
  font-size: 16px;
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 16px;
  padding-bottom: 8px;
  border-bottom: 2px solid #e5e7eb;
}

.config-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 24px;
}

.config-item label {
  font-weight: 500;
  color: #374151;
  white-space: nowrap;
  text-align: left;
}

.config-input {
  padding: 12px 15px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  font-size: 15px;
  width: 100%;
  max-width: 1200px;
}

.config-input:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.config-input-wrapper {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.config-hint {
  font-size: 12px;
  color: #9ca3af;
  line-height: 1.4;
  text-align: left;
}

.config-item:last-child {
  margin-bottom: 0;
}

.action-bar {
  margin-top: 24px;
  text-align: center;
}

.process-button {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border: none;
  padding: 14px 40px;
  border-radius: 8px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s;
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

.process-button:hover:not(.disabled) {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(102, 126, 234, 0.5);
}

.process-button.disabled {
  opacity: 0.5;
  cursor: not-allowed;
  transform: none;
}

.error-message {
  margin-top: 16px;
  padding: 12px;
  background-color: #fee2e2;
  border: 1px solid #fca5a5;
  border-radius: 6px;
  color: #991b1b;
  text-align: center;
}

.success-message {
  margin-top: 16px;
  padding: 12px;
  background-color: #d1fae5;
  border: 1px solid #6ee7b7;
  border-radius: 6px;
  color: #065f46;
  text-align: center;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
}

.download-button {
  background: linear-gradient(135deg, #10b981 0%, #059669 100%);
  color: white;
  border: none;
  padding: 8px 20px;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s;
  box-shadow: 0 2px 8px rgba(16, 185, 129, 0.3);
}

.download-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(16, 185, 129, 0.4);
}

.excel-preview {
  padding: 20px;
  background-color: white;
  border-radius: 12px;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

.excel-preview h3 {
  font-size: 18px;
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 2px solid #e5e7eb;
}

.table-container {
  overflow-x: auto;
  overflow-y: auto;
  max-height: 500px;
  min-height: 300px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
}

@media (min-height: 900px) {
  .table-container {
    max-height: 600px;
  }
}

.excel-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  table-layout: fixed;
}

.excel-table thead {
  background-color: #4472c4;
}

.excel-table th {
  color: white;
  font-weight: 600;
  padding: 12px 8px;
  text-align: left;
  border: 1px solid #3b82f6;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  position: sticky;
  top: 0;
  z-index: 10;
}

.excel-table td {
  padding: 10px 8px;
  border: 1px solid #e5e7eb;
  color: #374151;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.excel-table tbody tr:nth-child(even) {
  background-color: #f9fafb;
}

.excel-table tbody tr:hover {
  background-color: #f3f4f6;
}

.subtotal-row {
  background-color: #fff7ed !important;
  font-weight: 600;
  color: #92400e;
}

.total-row {
  background-color: #4472c4 !important;
  font-weight: 600;
  color: white;
}

.excel-table td:first-child {
  width: 60px;
  text-align: center;
}

.excel-table td:nth-child(2) {
  width: 200px;
}

.excel-table td:nth-child(3) {
  width: 250px;
}

.excel-table td:nth-child(4) {
  width: 150px;
}

.excel-table td:nth-child(5) {
  width: 120px;
}

.excel-table td:nth-child(6) {
  width: 100px;
}

.excel-table td:nth-child(7) {
  width: 100px;
}

.excel-table td:nth-child(8) {
  width: 120px;
  text-align: right;
}
</style>
