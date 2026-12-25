import { CaBabyphoneController } from './controller.js';
import { CaBabyphoneMenu } from './menu.js';
import { CaBabyphonePanel } from './panel.js';
import { CaBabyphoneSender } from './sender.js';
import { CaBabyphoneViewer } from './viewer.js';
import { caMixin } from '../core/mixin.js';

// The whole baby monitor; its parts only make sense together.
export const CaBabyphone = caMixin(
  CaBabyphoneController, CaBabyphonePanel, CaBabyphoneMenu, CaBabyphoneSender, CaBabyphoneViewer,
);

