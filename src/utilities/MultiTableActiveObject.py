#!/usr/bin/python
# Filename: MultiTableActiveObject.py
# Description: Multi-table Active record design pattern for ORM DB access
#
# Bugs fixed:
#   __getitem__    : IsProperty  → is_property  (AttributeError)
#                    rec.Get     → rec.get       (AttributeError)
#                    GetPropTable already handled via get_meta_property fix below
#   get_meta_property: GetPropTable → get_property_table  (AttributeError)
#   __setitem__    : IsProperty  → is_property  (AttributeError)
#                    rec.Set     → rec.set       (AttributeError)
#                    GetPropTable already handled via get_meta_property fix below
#                    rec.Set     → rec.set       (propid branch, AttributeError)
#                    rec.Add     → rec.add       (AttributeError)

from utilities.ActiveRecord import ActiveRecord

class MultiTableActiveObject:
	def __init__(self, rec, oid, fk_name):
		self.rec		= rec
		self.id			= oid
		self.fk_name	= fk_name
		return

	def get_id(self):
		return self.id
	
	def get_meta_property(self, field):
		"""Parse 'name' or 'name:type' and return (field_name, prop_table)."""
		field_type	= None
		ndx			= field.find(':')		
		if ndx != -1:
			field_type	= field[ndx+1:]
			field		= field[:ndx]
			
		return (field, self.get_property_table(field_type))   # was: self.GetPropTable
				
	def __getitem__(self, field):
		if self.is_property(field) == False:                  # was: self.IsProperty
			return self.rec.get(self.id, field)               # was: self.rec.Get

		rfield	= self.get_meta_property(field)
		field	= rfield[0]
		table	= rfield[1]
						
		t   	= (field,)
		c		= self.rec.conn.cursor()
		c.execute('SELECT value FROM {} WHERE name=? AND {}={} '.format(table, self.fk_name, self.id ), t )
		
		row	= c.fetchone()
		if row == None:
			return None
		return row[0]
		
		
	def __setitem__(self, field, value):
		if self.is_property(field) == False:                  # was: self.IsProperty
			return self.rec.set(self.id, field, value)        # was: self.rec.Set

		rfield	= self.get_meta_property(field)
		field	= rfield[0]
		table	= rfield[1]

		rec		= ActiveRecord( None, self.rec.conn, table )
		propid	= self.__get_meta_property_id(rec, field)
		
		# If a property already exists, update it
		if propid != None:
			rec.set( propid, 'value', value )                 # was: rec.Set
			return
			
		values = {
			self.fk_name:self.id,
			'name': field,
			'value': value }
				
		rec.add( values )                                     # was: rec.Add
		return

	def __get_meta_property_id(self, rec, field):
		t   = (field,)
		c	= rec.conn.cursor()
		c.execute('SELECT id FROM {} WHERE name=? AND {}={}'.format(rec.table, self.fk_name, self.id), t )
		row	= c.fetchone()
		if row == None:
			return None
		return row[0]
	

if __name__ == '__main__':
    test = MultiTableActiveObject()
