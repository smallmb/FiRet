import type { Plugin } from 'vite'
export function nativePages(): Plugin
export function pageDocument(html: string): { html: string; title: string; scripts: string[]; styles: string[]; inlineStyles: string[]; htmlClass: string; bodyClass: string }
