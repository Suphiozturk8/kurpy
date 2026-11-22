class CallableModule:
    def __init__(self, module, func=None):
        self._module = module
        self._func = func

    def __call__(self, *args, **kwargs):
        if self._func is None:
            raise TypeError(f'{type(self).__name__} object is not callable')
        return self._func(*args, **kwargs)

    def __getattr__(self, name):
        if name.startswith('__') or self._module is None:
            raise AttributeError(name)
        return getattr(self._module, name)

    def __dir__(self):
        names = set(super().__dir__())
        if self._module is not None:
            names |= set(dir(self._module))
        return sorted(names)


__all__ = ['CallableModule']
