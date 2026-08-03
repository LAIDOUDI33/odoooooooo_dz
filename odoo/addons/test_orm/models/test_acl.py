from odoo import fields, models


class TestOrmAcl(models.Model):
    _name = 'test_orm.acl'
    _description = 'Test ORM ACL'

    name = fields.Char()
    many2one_id = fields.Many2one('test_orm.acl.relations')


class TestOrmAclRelations(models.Model):
    _name = 'test_orm.acl.relations'
    _description = 'test_orm.acl.relations'

    name = fields.Char()
