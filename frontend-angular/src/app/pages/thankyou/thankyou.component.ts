import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { trigger, transition, style, animate } from '@angular/animations';
import { LayoutComponent } from '../../components/layout/layout.component';

@Component({
  selector: 'app-thankyou',
  standalone: true,
  imports: [CommonModule, RouterLink, LayoutComponent],
  templateUrl: './thankyou.component.html',
  styleUrls: ['./thankyou.component.css'],
  animations: [
    trigger('fadeInUp', [
      transition(':enter', [
        style({ opacity: 0, transform: 'translateY(20px)' }),
        animate('500ms', style({ opacity: 1, transform: 'translateY(0)' }))
      ])
    ])
  ]
})
export class ThankyouComponent {}
