import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({
 base:'/platform/', plugins:[react()],
 build:{outDir:'dist',emptyOutDir:true,rollupOptions:{input:'react/index.html'}},
 server:{port:5173,strictPort:true,proxy:{
 '/api':'http://127.0.0.1:8000','/browser-auth':'http://127.0.0.1:8000','/app':'http://127.0.0.1:8000'
 }}
})
