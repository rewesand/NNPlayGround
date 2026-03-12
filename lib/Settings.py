import json
from os.path import exists, isdir
from os import mkdir

class Settings():

    _settings = {}
    _auto_sync = True
    _file_name = 'settings.ini'

    def __init__(self, file_name:str = _file_name, auto_sync:bool = _auto_sync):
        if not isdir('settings'):
            mkdir('settings')
        self._auto_sync = auto_sync
        file_name = 'settings/' + file_name
        self.setFileName(file_name)
        if auto_sync == True:
            self.load()

    def load(self):
        if exists(self._file_name):
            file = open(self._file_name, 'r')
            file_txt = file.read()
            file_txt = file_txt.strip()
            if len(file_txt) > 3:
                #"{k:3}" - is minimum 5 symbols for settings
                sett = json.loads(file_txt)
                if len(self._settings) > 0:
                    self.overlook(sett)
                else:
                    self._settings = sett
            file.close()
        return self

    def sync(self):
        if not isdir('settings'):
            mkdir('settings')
        file = open(self._file_name, 'w')
        if len(self._settings) > 0:
            file.write(json.dumps(self._settings))
        file.close()
        return self

    def __setitem__(self, key, value):
        if type(key) == str:
            self._settings[key] = value
        else:
            raise KeyError('Settings[item] = value # item must be str and 1 argument')
        if self._auto_sync == True:
            self.sync()
        return self

    def __getitem__(self, item):
        if type(item) == str:
            if item in self._settings:
                return self._settings[item]
            else:
                raise ValueError('Settings["'+item+'"] - not config item')
        elif type(item) == tuple:
            if len(item) > 2:
                raise ValueError('Settings[ "key" , value_if_not_item ] - 2 arguments ')
            (key, def_value) = item
            if type(key) == str:
                if key in self._settings:
                    return self._settings[key]
                else:
                    self._settings[key] = def_value
                    if self._auto_sync == True:
                        self.sync()
                    return def_value
            else:
                raise KeyError('Settings[ "key" , value_if_not_item ] - key type must be str')
        else:
            raise KeyError('set item value type must be "str" or "tuple", a["item"] or a["item", value_if_not_item] ')

    def __str__(self, *args):
        return self._settings.__str__()

    def __iadd__(self, items):
        """
        Settings.default({key1:value1,....})
        if key is already, than ignore.
        But if key is new item add to settings new item with value1
        """
        if type(items) != dict:
            raise KeyError("Settings += items - items must be dict {key1:value1,....}")
        if len(items)>0:
            d2 = 0
            for k in items:
                if type(k) != str:
                    raise KeyError(
                        "Settings += items - items must be dict {key1:value1,....}, kye:str, value: primitive - int str, bool, float...")
                #check variable in primitive
                if  hasattr(items[k], '__dict__'):
                    #if items ha key: class or func
                    raise KeyError("Settings += items - items must be dict {key1:value1,....}, value = int, str, bool, float...")
            for key in items:
                if type(key) == str:
                    self._settings[key] = items[key]
            if self._auto_sync == True:
                self.sync()
        return self

    def overlook(self, items, def_value=None):
        """
        Settings.values({key1:value1,....})
        if key is already, than ignore.
        But if key is new item add to settings new item with value1
        """
        must_sync = False
        if type(items) == str and def_value is not None:
            return self.__getitem__((items, def_value))
        elif type(items) != dict:
            raise KeyError("Settings.overlook - items must be dict {key1:value1,....} or 2 arguments (key, value)")
        if len(items) > 0:
            d2 = 0
            for k in items:
                # check variable in primitive
                if hasattr(items[k], '__dict__'):
                    # if items ha key: class or func
                    raise KeyError(
                        "Settings += items - items must be dict {key1:value1,....}, value = int, str, bool, float...")
            for key in items:
                if key not in self._settings:
                    if must_sync == False: must_sync = True
                    self._settings[key] = items[key]
        if self._auto_sync == True and must_sync == True:
            self.sync()
        return self

    def update(self, items):
        return self.__iadd__(items)

    def setFileName(self, name:str=None):
        if name != "":
            self._file_name = name