/**
 * 模块职责：前端应用渲染入口。
 *
 * - 引入全局样式 `./styles/index.css`
 * - 挂载 React 根组件 `<App />` 到 `#root`
 */

import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import './styles/index.css';

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('未找到 #root 挂载节点');
}

createRoot(rootElement).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
