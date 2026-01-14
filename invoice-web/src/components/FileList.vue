<template>
  <div class="file-list">
    <div v-if="sortedFiles.length === 0" class="empty-state">
      <p>暂无文件</p>
    </div>

    <div v-for="category in ['image', 'pdf', 'word']" :key="category" class="category-section">
      <div v-if="getFilesByCategory(category).length > 0" class="category-header">
        <h3>{{ getCategoryName(category) }}</h3>
        <span class="file-count">{{ getFilesByCategory(category).length }} 个文件</span>
      </div>
      
      <div class="files-grid">
        <div 
          v-for="(file, index) in getFilesByCategory(category)" 
          :key="file.id"
          class="file-card"
          :class="{ 'processing': file.processing, 'done': file.extracted }">
          <div class="file-type-icon">
            <svg v-if="category === 'image'" viewBox="0 0 24 24" fill="none" stroke="currentColor">
              <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
              <circle cx="8.5" cy="8.5" r="1.5"/>
              <polyline points="21 15 16 10 5 21"/>
            </svg>
            <svg v-else-if="category === 'pdf'" viewBox="0 0 24 24" fill="none" stroke="currentColor">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
              <text x="8" y="18" font-size="6" fill="currentColor">PDF</text>
            </svg>
            <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
              <text x="6" y="18" font-size="6" fill="currentColor">DOC</text>
            </svg>
          </div>
          <div class="file-info">
            <div class="file-name">{{ file.name }}</div>
            <div class="file-meta">{{ formatFileSize(file.size) }}</div>
          </div>
          <div v-if="file.processing" class="status processing">
            <span class="spinner"></span>
            处理中...
          </div>
          <div v-else-if="file.extracted" class="status done">
            ✓ 已提取
          </div>
          <div v-else class="status pending">
            等待处理
          </div>
          <button class="remove-button" @click="$emit('remove', file.id)">×</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue';

const props = defineProps({
  files: {
    type: Array,
    required: true,
  },
});

const emit = defineEmits(['remove']);

const sortedFiles = computed(() => {
  return [...props.files].sort((a, b) => {
    const categoryOrder = ['image', 'pdf', 'word'];
    const aCategory = getFileCategory(a);
    const bCategory = getFileCategory(b);
    return categoryOrder.indexOf(aCategory) - categoryOrder.indexOf(bCategory);
  });
});

const getFileCategory = (file) => {
  const type = file.type || '';
  const name = file.name.toLowerCase();
  
  if (type.startsWith('image/') || name.match(/\.(jpg|jpeg|png|gif|bmp|webp)$/)) {
    return 'image';
  } else if (type === 'application/pdf' || name.endsWith('.pdf')) {
    return 'pdf';
  } else if (name.match(/\.(doc|docx)$/)) {
    return 'word';
  }
  return 'other';
};

const getFilesByCategory = (category) => {
  return sortedFiles.value.filter(file => getFileCategory(file) === category);
};

const getCategoryName = (category) => {
  const names = {
    image: '图片文件',
    pdf: 'PDF文档',
    word: 'Word文档',
  };
  return names[category] || category;
};

const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return (bytes / Math.pow(k, i)).toFixed(2) + ' ' + sizes[i];
};
</script>

<style scoped>
.file-list {
  margin-top: 20px;
}

.empty-state {
  text-align: center;
  padding: 40px;
  color: #9ca3af;
}

.category-section {
  margin-bottom: 24px;
}

.category-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 2px solid #e5e7eb;
}

.category-header h3 {
  margin: 0;
  font-size: 16px;
  color: #1f2937;
}

.file-count {
  color: #6b7280;
  font-size: 12px;
  background-color: #f3f4f6;
  padding: 2px 8px;
  border-radius: 12px;
}

.files-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 12px;
}

.file-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background-color: white;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  position: relative;
  transition: all 0.2s;
}

.file-card:hover {
  border-color: #3b82f6;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.file-card.processing {
  border-color: #f59e0b;
  background-color: #fffbeb;
}

.file-card.done {
  border-color: #10b981;
  background-color: #ecfdf5;
}

.file-type-icon {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: #f3f4f6;
  border-radius: 6px;
}

.file-type-icon svg {
  width: 24px;
  height: 24px;
  color: #6b7280;
}

.file-info {
  flex: 1;
  min-width: 0;
}

.file-name {
  font-size: 14px;
  color: #1f2937;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 4px;
}

.file-meta {
  font-size: 12px;
  color: #6b7280;
}

.status {
  font-size: 12px;
  padding: 4px 8px;
  border-radius: 4px;
  font-weight: 500;
}

.status.processing {
  color: #d97706;
  background-color: #fef3c7;
  display: flex;
  align-items: center;
  gap: 6px;
}

.spinner {
  width: 12px;
  height: 12px;
  border: 2px solid #d97706;
  border-top-color: transparent;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.status.done {
  color: #059669;
  background-color: #d1fae5;
}

.status.pending {
  color: #6b7280;
  background-color: #f3f4f6;
}

.remove-button {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  background-color: #fee2e2;
  color: #ef4444;
  border-radius: 4px;
  cursor: pointer;
  font-size: 16px;
  line-height: 1;
  transition: background-color 0.2s;
}

.remove-button:hover {
  background-color: #fecaca;
}
</style>
