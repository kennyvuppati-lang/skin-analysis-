import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    loadComponent: () => import('./pages/home/home.component').then(m => m.HomeComponent)
  },
  {
    path: 'questionnaire',
    loadComponent: () => import('./pages/questionnaire/questionnaire').then(m => m.QuestionnaireComponent)
  },
  {
    path: 'thankyou',
    loadComponent: () => import('./pages/thankyou/thankyou.component').then(m => m.ThankyouComponent)
  },
  {
    path: 'result',
    loadComponent: () => import('./pages/result/result.component').then(m => m.ResultComponent)
  },
  {
    path: 'skin-parameters',
    loadComponent: () =>
      import('./pages/skin-parameters/skin-parameters.component').then(m => m.SkinParametersComponent)
  },
  {
    path: '**',
    redirectTo: ''
  }
];
