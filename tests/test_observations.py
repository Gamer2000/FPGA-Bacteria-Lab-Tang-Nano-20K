"""Every rule and model-mode guide is reachable and has a meaningful diagram."""
import unittest
from unittest.mock import Mock
from rule_guide import GUIDE_NAMES, EXPLANATIONS, Diagram
from observations import mode_guide_index, HUNT_GUIDE, POISON_GUIDE, PRESET_GUIDE, INITIAL_GUIDE, TIME_GUIDE
from presentation import HUNT_MODES, POISON_MODES, HUNT_TIPS, POISON_TIPS

class ObservationsTest(unittest.TestCase):
    def test_mode_mapping(self):
        for kind,modes,indices,labels,tips in (
                ('hunt',HUNT_MODES,HUNT_GUIDE,HUNT_MODES,HUNT_TIPS),
                ('poison',POISON_MODES,POISON_GUIDE,tuple('Яд: '+x.lower() for x in POISON_MODES),POISON_TIPS)):
            self.assertEqual(len(modes),len(tips))
            for mode,index,label in zip(modes,indices,labels):
                self.assertEqual(mode_guide_index(kind,mode),index)
                self.assertEqual(GUIDE_NAMES[index],label)
                self.assertIn('Что смотреть:', '\n'.join(EXPLANATIONS[index]))
        self.assertEqual(len(set(HUNT_GUIDE+POISON_GUIDE)),7)
        with self.assertRaises(ValueError):mode_guide_index('bad','?')

    def test_all_topics(self):
        self.assertEqual(len(GUIDE_NAMES),len(EXPLANATIONS))
        self.assertEqual(len(GUIDE_NAMES),15)
        self.assertEqual((PRESET_GUIDE,INITIAL_GUIDE,TIME_GUIDE),(12,13,14))
        for index,topics in enumerate(EXPLANATIONS):
            self.assertTrue(all(':' in t for t in topics[1:]))
            self.assertIn('Что смотреть:', '\n'.join(topics))
            canvas=Mock()
            canvas.winfo_width.return_value=600
            canvas.winfo_height.return_value=230
            Diagram(canvas).render(index)
            self.assertGreater(canvas.create_text.call_count,1)
            for call in canvas.create_text.call_args_list:
                x,y=call.args[:2]
                self.assertTrue(0<=x<=600 and 0<=y<=230)

    def test_poison_examples_use_distinct_outcomes(self):
        expected={9:'Яд исчез',10:'Возврат по интервалу',11:'Яд остался'}
        for i,word in expected.items():
            c=Mock()
            c.winfo_width.return_value=600;c.winfo_height.return_value=230
            Diagram(c).render(i)
            self.assertIn(word,[a.kwargs.get('text') for a in c.create_text.call_args_list])
        self.assertIn('не должен увеличиваться','\n'.join(EXPLANATIONS[7]))
        self.assertIn('100 против 100','\n'.join(EXPLANATIONS[8]))
