"""Vector rig in logical pixels. Each articulated part has its own pivot."""
from functools import lru_cache
import math
import re
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QColor, QPainter, QPainterPath, QPen, QLinearGradient,
                            QRadialGradient, QPixmap, QIcon)

INK='#080212'
ICE='#00e5ff'
MINT='#00ff91'
PINK='#ff0055'
SNOW='#fff7ff'


@lru_cache(maxsize=384)
def path(d):
    it = iter(re.findall(r'[MLCQZ]|-?[0-9.]+',d))
    p = QPainterPath()
    for c in it:
        if c=='Z':
            p.closeSubpath()
            continue
        fn,n = {'M':(p.moveTo,2),'L':(p.lineTo,2),'Q':(p.quadTo,4),'C':(p.cubicTo,6)}[c]
        fn(*(float(next(it)) for _ in range(n)))
    return p



from pathlib import Path
from motion import ease


@lru_cache(maxsize=4)
def source(name):
    """Use the supplied sheets verbatim. Source coordinates are in native pixels."""
    pix=QPixmap(str(Path(__file__).parent/'media'/name))
    if pix.isNull():
        raise FileNotFoundError(name)
    return pix


@lru_cache(maxsize=48)
def mesh(coords):
    pts=iter(map(float,coords.split()))
    part=QPainterPath()
    part.moveTo(next(pts),next(pts))
    for x,y in zip(pts,pts):
        part.lineTo(x,y)
    part.closeSubpath()
    return part


def layer(p,outline,atlas='poses.png'):
    geometry=mesh(outline)
    p.save()
    p.setClipPath(geometry,Qt.IntersectClip)
    bounds=geometry.boundingRect().adjusted(-1,-1,1,1)
    p.drawPixmap(bounds,source(atlas),bounds)
    p.restore()


def pivot(p,x,y,angle):
    p.translate(x,y)
    p.rotate(angle)
    p.translate(-x,-y)


# Front view. Mesh seams follow the actual cut lines of the character.
CROWN="""222 174 260 137 248 139 240 103 252 102 296 45 301 52 285 68 267 90
280 79 281 126 282 86 354 67 358 61 348 59 345 51 325 38 329 37 367 50
379 45 370 55 388 41 390 45 378 57 370 59 361 68 378 62 374 69 341 102
325 116 327 124 339 104 354 108 371 85 367 95 404 64 411 67 422 70 429 38
431 39 432 91 438 95 437 119 431 113 432 97 411 79 385 122 372 118 371 138
389 128 392 111 395 113 399 159 406 166 410 136 416 124 419 172 428 163 436 165
444 141 447 144 439 210 442 221 439 244 434 247 433 225 415 229 409 268 406 201
395 215 386 201 377 210 382 232 366 218 357 211 341 226 333 224 321 210 316 200
311 239 307 236 302 226 281 207 264 260 262 259 277 199 265 241 250 240 256 234
260 214 252 218"""
CHEST="""323 224 330 225 332 212 345 211 341 227 348 221 347 232 351 238
344 255 335 265 338 280 344 300 336 304 307 303 299 294 317 278 322 268 318 252
308 242"""
HAND_L="""312 237 321 248 297 263 292 267 264 277 261 291 263 303 259 303
255 294 246 293 239 307 235 309 240 295 228 306 225 303 239 292 225 293 225 289
241 287 236 280 240 278 248 284 257 281 260 274 283 263 295 252"""
HAND_R="""349 230 359 228 361 232 361 260 363 274 370 293 374 326 377 342
388 355 391 369 388 372 386 367 385 376 381 375 381 369 377 373 374 370 378 362
378 355 373 350 372 362 368 365 367 350 371 337 361 316 353 294 351 288 353 266
347 247 341 243"""
BELT="""305 299 339 296 345 306 354 355 331 335 317 318"""
THIGH_L="""301 309 310 300 325 318 326 348 321 383 325 396 317 401 306 354 302 334"""
SHIN_L="""316 384 323 384 331 411 327 458 336 493 336 510 331 511 330 506 321 526
317 526 317 512 321 492 315 481 315 461 310 413"""
GREEN_1="""299 363 306 363 310 396 318 449 319 477 312 467 304 439 289 388
288 378 293 384 303 385"""
GREEN_2="""285 454 299 445 303 469 308 504 302 503 296 486"""
GREEN_3="""315 479 321 481 319 507 313 509"""
THIGH_R="""325 313 342 313 352 353 359 394 347 395 331 347 325 337"""
SHIN_R="""346 382 357 382 369 415 371 448 382 492 389 504 391 530 385 528
375 519 371 485 352 429"""
PINK_FIN="""385 435 389 436 401 431 402 422 407 403 410 404 412 395 416 396
409 437 394 507 384 495"""
SEAT_L="""497 376 464 368 441 367 312 373 311 380 362 413 493 414 511 406"""
SEAT_R="""489 357 520 357 542 366 583 380 598 385 626 373 615 388 638 395
645 410 593 457 539 511 518 526 507 563 475 563 490 538 509 523 517 487
538 434 592 410 563 416 528 411 490 421"""
SEAT_BOOT="""245 247 279 286 295 339 320 395 334 422 365 463 378 500
366 501 337 461 321 454 281 405 281 390 317 407 268 353 251 304"""
SEAT_SPLINTERS="""221 313 237 247 250 265 257 331 270 391 256 401 241 332"""
SEAT_PINK="""526 549 571 479 577 468 577 493 590 472 646 395 659 388 670 395
692 378 622 463 606 491 597 480 546 546 531 558"""
SEAT_TORSO="""465 249 489 254 501 229 518 232 514 254 539 253 540 277
523 333 533 363 549 378 524 409 491 420 476 373 462 368 477 358 469 296"""



def head(p,m):
    p.save()
    pivot(p,338,217,m.tilt)
    p.translate(m.aim[0]*2.05,m.aim[1]*1.65+1.4*m.sleep)
    # Continuous displacement at each hair root. The ends lag behind turns.
    for left,right,hinge,lag in [(202,289,289,m.hair_l),(288,393,340,0.),(392,466,392,m.hair_r)]:
        p.save()
        p.setClipRect(QRectF(left,18,right-left,268),Qt.IntersectClip)
        p.translate(hinge,155)
        p.shear(0,lag*.019)
        p.scale(1+abs(lag)*.002,1)
        p.translate(-hinge,-155)
        layer(p,CROWN)
        p.restore()
    for x,y,r in [(333.6,208,3.8),(350.1,202.9,5.1)]:
        p.save()
        p.translate(x,y)
        p.rotate(-15)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(INK))
        p.drawEllipse(QPointF(),r+.41,r+.52)
        p.translate(m.look[0]*1.16,m.look[1]*1.06)
        p.scale(1+.12*m.startle,m.blink*(1+.14*m.startle-.12*m.joy))
        p.setPen(QPen(QColor('#1efb74'),.56))
        p.drawEllipse(QPointF(),r,r+.15)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#0064d4' if m.mood!='error' else PINK))
        p.drawEllipse(QPointF(),r*.66,r*.7)
        p.setBrush(QColor('#f6f7ff'))
        p.drawEllipse(QPointF(.2,-.12),r*.32,r*.35)
        p.restore()
    if m.mouth>.025 or m.startle>.05 or m.joy>.05:
        p.translate(342,216)
        p.rotate(-12)
        p.scale(1+.27*m.joy-.23*m.startle,.24+1.95*m.mouth+.24*m.joy)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(SNOW))
        p.drawPath(path('M-7 0 L-4 -1 L-3 0 L0 -1 L2 0 L7 -1 L3 2 L0 1 L-3 3 Z'))
    p.restore()


def leg(p,m,right):
    if right:
        hip,knee,tip=(333,315),(353,389),(389,528)
        upper,lower=THIGH_R,SHIN_R
        fins=(PINK_FIN,)
    else:
        hip,knee,tip=(316,309),(321,389),(320,524)
        upper,lower=THIGH_L,SHIN_L
        fins=(GREEN_1,GREEN_2,GREEN_3)
    a,b=m.leg(hip,knee,tip,.5 if right else 0)
    sway=(1-m.walk)*(.7*m.weight+.38*m.breath)
    p.save()
    pivot(p,*hip,a+sway)
    layer(p,upper)
    pivot(p,*knee,b-1.42*sway)
    layer(p,lower)
    # Floating ankle pieces trail each stride.
    p.translate((1 if right else -1)*m.drift,1.9*math.sin(m.t*2.35+(.6 if right else -.6)))
    pivot(p,*knee,1.25*m.step)
    for part in fins:
        layer(p,part)
    p.restore()


def arms(p,m):
    # Each elbow has an overlap strip, so turning a wrist never cuts the arm.
    p.save()
    pivot(p,316,243,m.hand)
    p.save()
    p.setClipRect(QRectF(288,220,43,78),Qt.IntersectClip)
    layer(p,HAND_L)
    p.restore()
    pivot(p,290,261,8*m.joy+4*m.curious+2*m.speech_beat+.8*(m.wrist-m.hand))
    p.save()
    p.setClipRect(QRectF(257,238,35,80),Qt.IntersectClip)
    layer(p,HAND_L)
    p.restore()
    pivot(p,260,280,8*m.listen+8*m.joy*math.sin(m.t*11)+1.4*(m.fingers-m.wrist))
    p.setClipRect(QRectF(212,240,48,90),Qt.IntersectClip)
    layer(p,HAND_L)
    p.restore()
    p.save()
    pivot(p,353,238,m.arm)
    p.save()
    p.setClipRect(QRectF(330,214,65,78),Qt.IntersectClip)
    layer(p,HAND_R)
    p.restore()
    pivot(p,361,290,1.15*(m.elbow-m.arm)+2.4*m.step+1.8*m.drift)
    p.save()
    p.setClipRect(QRectF(335,288,66,50),Qt.IntersectClip)
    layer(p,HAND_R)
    p.restore()
    pivot(p,373,336,-4.5*m.drift+3*m.talk+3*m.step)
    p.setClipRect(QRectF(335,335,66,55),Qt.IntersectClip)
    layer(p,HAND_R)
    p.restore()


def seated(p,m):
    p.save()
    p.translate(333,300)
    p.scale(.49,.65)
    p.translate(-500,-397)
    p.save()
    pivot(p,489,392,.74*math.sin(m.t*1.77))
    layer(p,SEAT_L,'seat.png')
    pivot(p,323,386,2.4*math.sin(m.t*2.36-.4)+1.8*m.joy)
    layer(p,SEAT_BOOT,'seat.png')
    layer(p,SEAT_SPLINTERS,'seat.png')
    p.restore()
    p.save()
    pivot(p,515,391,-.82*math.sin(m.t*1.77-.42))
    layer(p,SEAT_R,'seat.png')
    p.setPen(QPen(QColor('#970865'),1))
    p.setBrush(QColor('#ff003e'))
    p.drawPath(path('M476 562 L508 560 L465 611 Z'))
    pivot(p,604,404,2.1*math.sin(m.t*2.08-1.1))
    layer(p,SEAT_PINK,'seat.png')
    p.restore()
    p.restore()


def draw(p,m,phase=1):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.translate(200,358)
    p.scale(1.38,1.38)
    p.translate(-335,-282)
    p.setOpacity(phase)
    if phase<1:
        p.translate(6*math.sin(phase*65),12*(1-phase))
    # Fold the legs before changing the sheet. The head remains a single
    # continuous part throughout the transition.
    fold=ease((m.seat-.26)/.48)
    drop=96*ease(m.seat)
    p.translate(m.hip_x,m.hip_y+drop-2*m.seat)
    if fold<1:
        p.save()
        p.setOpacity(phase*(1-fold))
        p.translate(324,300)
        p.scale(1.,1-.43*m.seat)
        p.translate(-324,-300)
        leg(p,m,True)
        leg(p,m,False)
        layer(p,BELT)
        p.restore()
    if fold>0:
        p.save()
        p.setOpacity(phase*fold)
        p.translate(333,300)
        p.scale(.62+.38*m.seat,1.)
        p.translate(-333,-300)
        seated(p,m)
        p.restore()
    pivot(p,323,294,m.lean)
    p.translate(324,298)
    p.scale(1+.006*m.breath,1+.019*m.breath-.042*m.sleep+.013*m.speech_beat)
    p.translate(-324,-298)
    if fold<1:
        p.save()
        p.setOpacity(phase*(1-fold))
        arms(p,m)
        layer(p,CHEST)
        p.restore()
    if fold>0:
        p.save()
        p.setOpacity(phase*fold)
        p.translate(333,300)
        p.scale(.58,.65)
        p.translate(-500,-397)
        layer(p,SEAT_TORSO,'seat.png')
        p.restore()
    p.translate(-7*m.seat,-14*m.seat+.48*m.hair_lift)
    head(p,m)
    if m.mood in ('think','listen','error','surprise'):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ICE if m.mood!='error' else PINK))
        for i in range(3):
            p.drawRect(QRectF(371+i*5,228-i*4,2,3+3*math.sin(7*m.t+i)))
    if phase<1:
        p.setOpacity(1-phase)
        for i in range(44):
            p.fillRect(QRectF(226+132*abs(math.sin(m.t*11+i)),i*11+45,13+25*math.cos(i)**2,2),
                       QColor(ICE if i%2 else PINK))
    p.restore()


def avatar(size=128):
    im=QPixmap(size,size)
    im.fill(Qt.transparent)
    p=QPainter(im)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRectF(0,0,size,size),source('portrait.webp'),QRectF(11,82,436,436))
    p.end()
    return im
