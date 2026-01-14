<template>
  <div class="file-upload">
    <div class="upload-area" 
         @dragover.prevent="handleDragOver" 
         @dragleave.prevent="handleDragLeave"
         @drop.prevent="handleDrop"
         :class="{ 'drag-over': isDragOver }">
      <div class="upload-content">
        <svg class="upload-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"/>
        </svg>
        <p class="upload-text">拖拽文件到此处，或</p>
        <button class="upload-button" @click="triggerFileInput">选择文件</button>
        <input 
          type="file" 
          ref="fileInput" 
          @change="handleFileSelect" 
          multiple 
          accept="image/*,.pdf,.doc,.docx"
          style="display: none">
        <p class="upload-hint">支持图片、PDF、Word文档</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue';

const emit = defineEmits(['files-selected']);

const fileInput = ref(null);
const isDragOver = ref(false);

const handleDragOver = () => {
  isDragOver.value = true;
};

const handleDragLeave = () => {
  isDragOver.value = false;
};

const handleDrop = (e) => {
  isDragOver.value = false;
  const files = Array.from(e.dataTransfer.files);
  emit('files-selected', files);
};

const triggerFileInput = () => {
  fileInput.value?.click();
};

const handleFileSelect = (e) => {
  const files = Array.from(e.target.files);
  emit('files-selected', files);
};
</script>

<style scoped>
.file-upload {
  margin-bottom: 20px;
}

.upload-area {
  border: 2px dashed #d1d5db;
  border-radius: 8px;
  padding: 40px;
  text-align: center;
  transition: all 0.3s;
  background-color: #f9fafb;
}

.upload-area.drag-over {
  border-color: #3b82f6;
  background-color: #eff6ff;
}

.upload-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.upload-icon {
  width: 48px;
  height: 48px;
  color: #6b7280;
}

.upload-text {
  color: #374151;
  font-size: 16px;
}

.upload-button {
  background-color: #3b82f6;
  color: white;
  border: none;
  padding: 10px 24px;
  border-radius: 6px;
  font-size: 14px;
  cursor: pointer;
  transition: background-color 0.2s;
}

.upload-button:hover {
  background-color: #2563eb;
}

.upload-hint {
  color: #6b7280;
  font-size: 12px;
}
</style>
