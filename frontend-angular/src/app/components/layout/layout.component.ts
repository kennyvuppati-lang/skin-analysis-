import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-layout',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <div class="min-h-screen bg-gray-100">
      <div class="fixed top-0 w-full bg-[#0066CC] shadow-md z-30">
        <div class="mx-auto flex h-16 max-w-7xl items-center justify-between px-6">
          <a routerLink="/" class="flex items-center gap-3">
            <img
              src="/assets/myskin-logo.svg"
              alt="My Skin Doctor"
              class="h-10 w-auto"
              style="width: 150px; height: 40px;"
            />
          </a>
          <div class="text-white text-2xl font-light">
            <span class="font-semibold">Online</span> skin assessment
          </div>
        </div>
      </div>
      <main class="pt-24 pb-12">
        <ng-content></ng-content>
      </main>
    </div>
  `
})
export class LayoutComponent {}
