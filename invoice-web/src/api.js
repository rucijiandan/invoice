import axios from 'axios';

const api = axios.create({
  baseURL: '',  // 使用相对路径，自动适配当前访问的地址
  timeout: 60000,
});

export const uploadAndProcess = async (formData) => {
  const response = await api.post('/api/process-invoices', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    responseType: 'blob',
  });
  return response;
};

export default api;
