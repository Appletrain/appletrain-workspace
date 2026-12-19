"""Check access to wardrobe on the offline test account. No purchase or entitlement write."""
from extensions import *
sc=begin('R271','wardrobe')
sc.tap('N')
sc.add('probe.read',fields=['screen','role','shop','inventory','modifiers'])
sc.add('capture.shot',label='wardrobe')
sc.add('ui.open',screen='none')
sc.wait(5)
sc.tap('E')
sc.add('capture.shot',label='inventory')
sc.add('ui.open',screen='none')
sc.wait(6)
after(sc)
