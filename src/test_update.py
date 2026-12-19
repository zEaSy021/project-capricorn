import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import unittest
from datetime import datetime,timezone
from math import hypot,cos,sin,radians
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter,QImage
from art import draw
from bridge import windows_for,remaining,quota
from motion import Motion, Spring,foot_path,solve_leg,STRIDE
from photos import subject,cat_asset,safe_link,CAT_PAGE
from weather import forecast_request,report
from widgets import Message

app=QApplication.instance() or QApplication([])


class Update(unittest.TestCase):
    def test_quota_two_periods(self):
        snapshot={'limitId':'codex','primary':{'usedPercent':38,'windowDurationMins':300},
                  'secondary':{'usedPercent':38,'windowDurationMins':10080}}
        data=dict(rateLimitsByLimitId={'codex':snapshot},rateLimits=snapshot,ordinaryUsageAllowed=True)
        rows=windows_for(data)
        self.assertEqual(len(rows),2)
        self.assertEqual(remaining(rows),'Queda 62 % · 5 h')
        self.assertEqual(rows[1]['period'],'7 días')
        snapshot['secondary']['usedPercent']=100
        self.assertIs(quota(data)[0],False)

    def test_weather_language(self):
        for text,days in [('¿Qué tiempo hace en Madrid?',0),('el tiempo en madrid',0),
                          ('¿Va a llover mañana en Madrid?',1),('Tiempo en Madrid pasado mañana',2)]:
            self.assertEqual(forecast_request(text),('madrid',days))
        for text in ['Busca mi correo en Madrid','tiempo en www.test.com','clima en casa y mi correo',
                     'Dime el tiempo en calle Real 43','en Madrid hace frío']:
            self.assertIsNone(forecast_request(text))

    def test_weather_staleness(self):
        data={'utc_offset_seconds':3600,'current':dict(time='2026-12-19T18:00',temperature_2m=5.9,
                wind_speed_10m=24,apparent_temperature=.8,weather_code=3),
              'daily':dict(time=['2026-12-19'],temperature_2m_max=[10],temperature_2m_min=[3],
                           precipitation_probability_max=[95],weather_code=[3])}
        stamp=datetime(2026,12,19,17,8,tzinfo=timezone.utc)
        self.assertIn('5,9 °C',report(data,'Madrid, España',0,stamp))
        with self.assertRaises(ValueError):
            report(data,'Madrid, España',0,stamp.replace(day=20))

    def test_photo(self):
        t=subject('Hola! , enséñame una foto de un gato')
        self.assertEqual(t,'gato')
        self.assertFalse(subject('Mi foto de ayer se ha borrado'))
        self.assertFalse(subject('Enséñame una foto de mi escritorio'))
        msg=Message('assistant',t)
        msg.attach([cat_asset()])
        self.assertFalse(msg.photo.pics[0].isNull())
        self.assertEqual(CAT_PAGE,msg.photo.items[0]['page'])

    def test_safe_links(self):
        self.assertTrue(safe_link(QUrl(CAT_PAGE)))
        for s in ('file:///test','data:text/plain,test','javascript:void(0)','http://test.com',
                  'https://user:test@example.com','https://example.com:5467'):
            self.assertFalse(safe_link(QUrl(s)))

    def test_ground_contact(self):
        xs=[foot_path(i/100)[0]+STRIDE*i/100 for i in range(57)]
        self.assertLess(max(xs)-min(xs),1e-8)
        self.assertGreater(foot_path(.74)[1],10)

    def test_leg_kinematics(self):
        hip,knee,tip=(316,309),(321,389),(320,524)
        target=(341,505)
        for side in (-1,1):
            a,b=solve_leg(hip,knee,tip,target,side)
            x,y=hip
            for angle,start,end in ((a,hip,knee),(a+b,knee,tip)):
                co,si=cos(radians(angle)),sin(radians(angle))
                dx,dy=end[0]-start[0],end[1]-start[1]
                x+=co*dx-si*dy
                y+=si*dx+co*dy
            self.assertLess(hypot(x-target[0],y-target[1]),.001)

    def test_frame_independent(self):
        positions=[]
        for fps in (24,30,60,120):
            z=Spring(.46)
            for _ in range(fps//2):
                z.follow(1.,16,1/fps)
            positions.append(z.x)
        self.assertLess(max(positions)-min(positions),1e-6)
        self.assertGreater(min(positions),.99)

    def test_draw_poses(self):
        m=Motion(seed=8)
        for pose in ('quiet','walk','sit','peek'):
            for i in range(90):
                m.update(1/60,'talk',pose,(.3,-.4),1 if pose=='walk' else 0)
                if i%15==0:
                    m.words('hola')
                    im=QImage(400,716,QImage.Format_ARGB32_Premultiplied)
                    im.fill(0)
                    p=QPainter(im)
                    draw(p,m)
                    p.end()
                    self.assertTrue(any(im.pixelColor(x,y).alpha()>0 for x in range(110,290,15)
                                        for y in range(110,600,15)))


if __name__=='__main__':
    unittest.main(verbosity=2)
